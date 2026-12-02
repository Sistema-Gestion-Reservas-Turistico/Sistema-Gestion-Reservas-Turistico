"""HU-42: el cliente indica los ingredientes que quiere excluir o agregar en
un platillo de su pedido en BORRADOR (NEW-06) y declara sus alergias."""

import unicodedata
from dataclasses import replace
from typing import Any

from app.domain.exceptions.pedido import (
    DatosPedidoInvalidosError,
    PedidoNoEncontradoError,
    PedidoNoModificableError,
    PersistenciaPedidoError,
)
from app.domain.interfaces.alimentacion import RestauranteRepository
from app.domain.interfaces.pedido import PedidoRepository
from app.domain.models.preferencias_pedido import (
    MENSAJE_PEDIDO_NO_ENCONTRADO,
    MENSAJE_PREFERENCIAS_REGISTRADAS,
    PreferenciasPedidoData,
    PreferenciasPedidoResponse,
    RegistrarPreferenciasCreate,
)


MAXIMO_POR_LISTA = 20
LONGITUD_MAXIMA = 50


class RegistrarPreferenciasPedidoUseCase:
    def __init__(self, pedidos: PedidoRepository, restaurantes: RestauranteRepository) -> None:
        self._pedidos = pedidos
        self._restaurantes = restaurantes

    def ejecutar(
        self, id_pedido: int | str, id_cliente: int, datos: RegistrarPreferenciasCreate
    ) -> PreferenciasPedidoResponse:
        # 1. Formato (400).
        id_validado = _id_positivo(id_pedido, "El identificador del pedido no es válido")
        if datos.id_item is None:
            raise DatosPedidoInvalidosError("Debe indicar el platillo del pedido (id_item)")
        id_item = _id_positivo(datos.id_item, "El id_item debe ser un entero positivo")
        excluidos = _lista(datos.ingredientes_excluidos, "ingredientes_excluidos")
        agregados = _lista(datos.ingredientes_agregados, "ingredientes_agregados")
        alergias = [_normalizar(a).upper() for a in _lista(datos.alergias, "alergias")]
        repetidos = {_normalizar(i) for i in excluidos} & {_normalizar(i) for i in agregados}
        if repetidos:
            nombre = next(i for i in excluidos if _normalizar(i) in repetidos)
            raise DatosPedidoInvalidosError(f"Un ingrediente no puede excluirse y agregarse a la vez: {nombre}")

        try:
            # 2. Pedido del cliente (404) en BORRADOR (409), con el platillo indicado (400).
            pedido = self._pedidos.obtener(id_validado)
            if pedido is None or not pedido.pertenece_a(id_cliente):
                raise PedidoNoEncontradoError(MENSAJE_PEDIDO_NO_ENCONTRADO)
            if not pedido.admite_cambios:
                raise PedidoNoModificableError()
            item_pedido = next((i for i in pedido.items if i.id_item == id_item), None)
            if item_pedido is None:
                raise DatosPedidoInvalidosError(f"El platillo {id_item} no hace parte del pedido")

            # 3. Ingredientes del platillo y adicionales de la carta (HU-41) (400).
            restaurante = self._restaurantes.obtener_por_id(pedido.id_restaurante)
            platillo = next((i for i in restaurante.menu if i.id_item == id_item), None) if restaurante else None
            ingredientes = platillo.ingredientes if platillo else ()
            # Adicionales de la carta y los propios del platillo (HU-41).
            adicionales = (restaurante.adicionales if restaurante else ()) + (
                platillo.ingredientes_adicionales if platillo else ()
            )
            excluidos = [
                _canonico(i, ingredientes, "El ingrediente a excluir no pertenece al platillo seleccionado")
                for i in excluidos
            ]
            agregados = [
                _canonico(i, adicionales, "El ingrediente a agregar no está definido como adicional en la carta")
                for i in agregados
            ]

            # 4. Advertencia si una alergia coincide con un alérgeno del platillo.
            alergenos = {_normalizar(a).upper() for a in (platillo.alergenos if platillo else ())}
            advertencias = [
                f"El platillo {item_pedido.nombre} contiene {alergia}, declarado como alergia"
                for alergia in alergias
                if alergia in alergenos
            ]

            actualizado = self._pedidos.guardar_preferencias(
                id_validado,
                replace(
                    item_pedido,
                    ingredientes_excluidos=tuple(excluidos),
                    ingredientes_agregados=tuple(agregados),
                    alergias=tuple(alergias),
                ),
            )
        except (PedidoNoEncontradoError, PedidoNoModificableError, DatosPedidoInvalidosError):
            raise
        except Exception as error:
            raise PersistenciaPedidoError("No fue posible registrar las preferencias del pedido") from error

        return PreferenciasPedidoResponse(
            mensaje=MENSAJE_PREFERENCIAS_REGISTRADAS,
            data=PreferenciasPedidoData(
                id_pedido=actualizado.id_pedido,
                id_item=id_item,
                ingredientes_excluidos=excluidos,
                ingredientes_agregados=agregados,
                alergias=alergias,
                advertencias=advertencias,
                estado_pedido=actualizado.estado,
            ),
        )


def _normalizar(texto: str) -> str:
    """'  Chicharrón ' -> 'chicharron': sin tildes, espacios ni mayúsculas."""
    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )
    return " ".join(sin_tildes.split()).casefold()


def _canonico(ingrediente: str, permitidos: tuple[str, ...], mensaje: str) -> str:
    """El nombre tal como está en la carta ("chicharron" -> "Chicharrón")."""
    buscado = _normalizar(ingrediente)
    encontrado = next((p for p in permitidos if _normalizar(p) == buscado), None)
    if encontrado is None:
        raise DatosPedidoInvalidosError(f"{mensaje}: {ingrediente}")
    return encontrado


def _lista(valor: Any, campo: str) -> list[str]:
    """Lista de textos sin vacíos ni repetidos (en el orden recibido); None = []."""
    if valor is None:
        return []
    if not isinstance(valor, list) or not all(isinstance(v, str) for v in valor):
        raise DatosPedidoInvalidosError(f"El campo {campo} debe ser una lista de textos")
    resultado: list[str] = []
    vistos: set[str] = set()
    for texto in (" ".join(v.split()) for v in valor):
        if not texto:
            raise DatosPedidoInvalidosError(f"El campo {campo} no puede tener textos vacíos")
        if len(texto) > LONGITUD_MAXIMA:
            raise DatosPedidoInvalidosError(f"Cada texto de {campo} puede tener máximo {LONGITUD_MAXIMA} caracteres")
        if _normalizar(texto) not in vistos:
            vistos.add(_normalizar(texto))
            resultado.append(texto)
    if len(resultado) > MAXIMO_POR_LISTA:
        raise DatosPedidoInvalidosError(f"El campo {campo} admite máximo {MAXIMO_POR_LISTA} elementos")
    return resultado


def _id_positivo(valor: int | str, mensaje: str) -> int:
    if isinstance(valor, str):
        texto = valor.strip()
        valor = int(texto) if texto.isascii() and texto.isdigit() else 0
    if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
        raise DatosPedidoInvalidosError(mensaje)
    return valor
