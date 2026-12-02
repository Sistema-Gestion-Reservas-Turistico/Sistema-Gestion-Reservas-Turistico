"""NEW-06: el cliente arma su pedido con platillos de la carta (HU-43), lo
deja en BORRADOR para personalizarlo (HU-42) y luego lo confirma."""

from collections.abc import Callable, Iterable
from datetime import date
from typing import Any

from app.domain.entities.alimentacion import Restaurante
from app.domain.entities.menu_especial import precios_especiales_vigentes
from app.domain.entities.pedido import ItemPedido, Pedido
from app.domain.entities.reserva import ESTADO_CANCELADA
from app.domain.exceptions.menu_especial import RestauranteActivoNoEncontradoError
from app.domain.exceptions.pedido import (
    DatosPedidoInvalidosError,
    ItemNoDisponibleError,
    PedidoNoEncontradoError,
    PedidoNoModificableError,
    PersistenciaPedidoError,
    ReservaPedidoCanceladaError,
    ReservaPedidoNoEncontradaError,
)
from app.domain.interfaces.alimentacion import RestauranteRepository
from app.domain.interfaces.menu_especial import MenuEspecialRepository
from app.domain.interfaces.pedido import PedidoRepository
from app.domain.interfaces.reserva import ReservaRepository
from app.domain.models.pedido import (
    MENSAJE_PEDIDO_CONFIRMADO,
    MENSAJE_PEDIDO_CREADO,
    ItemPedidoData,
    PedidoData,
    PedidoResponse,
    RegistrarPedidoCreate,
)
from app.services.use_cases.consultar_avisos_destino import hoy_en_colombia
from app.services.use_cases.consultar_menu_restaurante import precio_json


MENSAJE_SIN_ITEMS = "El pedido debe incluir al menos un ítem con cantidad mayor a 0"
_ERRORES_NEGOCIO = (
    RestauranteActivoNoEncontradoError,
    DatosPedidoInvalidosError,
    ItemNoDisponibleError,
    ReservaPedidoNoEncontradaError,
    ReservaPedidoCanceladaError,
    PedidoNoEncontradoError,
    PedidoNoModificableError,
)


class RegistrarPedidoUseCase:
    def __init__(
        self,
        restaurantes: RestauranteRepository,
        menus_especiales: MenuEspecialRepository,
        reservas: ReservaRepository,
        pedidos: PedidoRepository,
        hoy: Callable[[], date] = hoy_en_colombia,
    ) -> None:
        self._restaurantes = restaurantes
        self._menus_especiales = menus_especiales
        self._reservas = reservas
        self._pedidos = pedidos
        self._hoy = hoy

    def ejecutar(self, id_cliente: int, datos: RegistrarPedidoCreate) -> PedidoResponse:
        # 1. Formato (400).
        id_restaurante = _entero_positivo(
            datos.id_restaurante,
            "Debe indicar el restaurante",
            "El identificador del restaurante debe ser un entero positivo",
        )
        cantidades = _validar_items(datos.items)
        id_reserva = None
        if datos.id_reserva is not None:
            id_reserva = _entero_positivo(
                datos.id_reserva, "", "El identificador de la reserva debe ser un entero positivo"
            )

        try:
            # 2. Reserva del cliente, si la indica (404 / 409).
            if id_reserva is not None:
                reserva = self._reservas.obtener_por_id(id_reserva)
                if reserva is None or not reserva.pertenece_a(id_cliente):
                    raise ReservaPedidoNoEncontradaError()
                if reserva.estado_reserva == ESTADO_CANCELADA:
                    raise ReservaPedidoCanceladaError()

            # 3. Restaurante activo (404); ítems suyos (400) y DISPONIBLES (409).
            restaurante = _restaurante_activo(self._restaurantes, id_restaurante)
            carta = verificar_disponibles(restaurante, cantidades)

            # 4. Precio especial vigente (HU-44) o regular, y registro.
            especiales = precios_especiales_vigentes(
                self._menus_especiales.listar_por_restaurante(id_restaurante), self._hoy()
            )
            pedido = self._pedidos.registrar(
                Pedido(
                    id_pedido=0,
                    id_cliente=id_cliente,
                    id_restaurante=id_restaurante,
                    id_reserva=id_reserva,
                    items=tuple(
                        ItemPedido(
                            id_item=id_item,
                            nombre=carta[id_item].nombre,
                            cantidad=cantidad,
                            precio_unitario=especiales.get(id_item, carta[id_item].precio),
                        )
                        for id_item, cantidad in cantidades.items()
                    ),
                )
            )
        except _ERRORES_NEGOCIO:
            raise
        except Exception as error:
            raise PersistenciaPedidoError() from error

        return PedidoResponse(MENSAJE_PEDIDO_CREADO, pedido_data(pedido))


class ConfirmarPedidoUseCase:
    """BORRADOR -> CONFIRMADO; desde entonces HU-42 responde 409."""

    def __init__(self, pedidos: PedidoRepository, restaurantes: RestauranteRepository) -> None:
        self._pedidos = pedidos
        self._restaurantes = restaurantes

    def ejecutar(self, id_pedido: int | str, id_cliente: int) -> PedidoResponse:
        id_validado = _id_pedido(id_pedido)
        try:
            pedido = self._pedidos.obtener(id_validado)
            if pedido is None or not pedido.pertenece_a(id_cliente):
                raise PedidoNoEncontradoError()
            if not pedido.admite_cambios:
                raise PedidoNoModificableError()
            # Un ítem pausado (HU-45) después de armar el pedido impide confirmarlo.
            restaurante = _restaurante_activo(self._restaurantes, pedido.id_restaurante)
            verificar_disponibles(restaurante, {i.id_item: i.cantidad for i in pedido.items})
            confirmado = self._pedidos.confirmar(id_validado)
        except _ERRORES_NEGOCIO:
            raise
        except Exception as error:
            raise PersistenciaPedidoError("No fue posible confirmar el pedido") from error

        return PedidoResponse(MENSAJE_PEDIDO_CONFIRMADO, pedido_data(confirmado))


def pedido_data(pedido: Pedido) -> PedidoData:
    return PedidoData(
        id_pedido=pedido.id_pedido,
        id_restaurante=pedido.id_restaurante,
        estado=pedido.estado,
        items=[
            ItemPedidoData(i.id_item, i.nombre, i.cantidad, precio_json(i.precio_unitario))
            for i in pedido.items
        ],
        total=precio_json(pedido.total),
    )


def verificar_disponibles(restaurante: Restaurante, ids_items: Iterable[int]) -> dict:
    """Carta del restaurante por id; 400 si un ítem no es suyo, 409 si no está DISPONIBLE."""
    carta = {item.id_item: item for item in restaurante.menu}
    for id_item in ids_items:
        item = carta.get(id_item)
        if item is None:
            raise DatosPedidoInvalidosError(
                f"El ítem {id_item} no pertenece al restaurante {restaurante.id_restaurante}"
            )
        if not item.disponible:
            raise ItemNoDisponibleError(id_item, item.estado)
    return carta


def _restaurante_activo(restaurantes: RestauranteRepository, id_restaurante: int) -> Restaurante:
    restaurante = restaurantes.obtener_por_id(id_restaurante)
    if restaurante is None or not restaurante.activo:
        raise RestauranteActivoNoEncontradoError()
    return restaurante


def _entero_positivo(valor: Any, mensaje_falta: str, mensaje_invalido: str) -> int:
    if valor is None:
        raise DatosPedidoInvalidosError(mensaje_falta)
    if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
        raise DatosPedidoInvalidosError(mensaje_invalido)
    return valor


def _validar_items(items: Any) -> dict[int, int]:
    """{id_item: cantidad}, en el orden recibido."""
    if not isinstance(items, list) or not items:
        raise DatosPedidoInvalidosError(MENSAJE_SIN_ITEMS)
    cantidades: dict[int, int] = {}
    for item in items:
        item = item if isinstance(item, dict) else {}
        id_item = _entero_positivo(
            item.get("id_item"),
            "Cada ítem debe indicar su id_item",
            "El id_item de cada ítem debe ser un entero positivo",
        )
        cantidad = item.get("cantidad")
        if isinstance(cantidad, bool) or not isinstance(cantidad, int) or cantidad <= 0:
            raise DatosPedidoInvalidosError(f"La cantidad del ítem {id_item} debe ser un entero mayor a 0")
        if id_item in cantidades:
            raise DatosPedidoInvalidosError(f"El ítem {id_item} está repetido en el pedido")
        cantidades[id_item] = cantidad
    return cantidades


def _id_pedido(id_pedido: int | str) -> int:
    if isinstance(id_pedido, str):
        texto = id_pedido.strip()
        id_pedido = int(texto) if texto.isascii() and texto.isdigit() else 0
    if isinstance(id_pedido, bool) or not isinstance(id_pedido, int) or id_pedido <= 0:
        raise DatosPedidoInvalidosError("El identificador del pedido no es válido")
    return id_pedido
