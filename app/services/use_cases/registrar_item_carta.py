"""HU-41: el administrador registra platillos, bebidas y combos en la carta
de un restaurante aliado activo.

El ítem queda DISPONIBLE y se ubica en la carta según ``orden``; lo ven los
clientes en la carta (HU-43), lo pueden pedir (NEW-06) y personalizar con sus
ingredientes y adicionales (HU-42).
"""

import unicodedata

from app.domain.entities.alimentacion import (
    ESTADO_ITEM_DISPONIBLE,
    MINIMO_COMPONENTES_COMBO,
    TIPO_ITEM_COMBO,
    TIPOS_ITEM,
    ItemMenu,
)
from app.domain.exceptions.item_carta import (
    DatosItemCartaInvalidosError,
    ItemCartaDuplicadoError,
    PersistenciaItemCartaError,
    RestauranteAliadoNoEncontradoError,
)
from app.domain.interfaces.alimentacion import RestauranteRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.domain.models.item_carta import (
    MENSAJE_ITEM_CARTA_REGISTRADO,
    ItemCartaData,
    ItemCartaResponse,
    RegistrarItemCartaCreate,
)
from app.domain.models.parametros_alojamiento_alimentacion import RESTRICCION_ALIMENTARIA
from app.services.use_cases.consultar_menu_restaurante import precio_json


MAX_NOMBRE = 100
MAX_DESCRIPCION = 500
MAX_URL = 500


class RegistrarItemCartaUseCase:
    def __init__(self, restaurantes: RestauranteRepository, valores: ValoresCategoriaRepository) -> None:
        self._restaurantes = restaurantes
        self._valores = valores

    def ejecutar(self, datos: RegistrarItemCartaCreate) -> ItemCartaResponse:
        # 1. Campos obligatorios y formatos (400).
        id_restaurante = _entero_positivo(
            datos.id_restaurante, "Debe indicar el restaurante",
            "El identificador del restaurante debe ser un entero positivo",
        )
        tipo_item = _tipo_item(datos.tipo_item)
        nombre = _texto(datos.nombre, "nombre del ítem", MAX_NOMBRE, obligatorio=True)
        descripcion = _texto(datos.descripcion, "descripción", MAX_DESCRIPCION)
        precio = _precio(datos.precio)
        ingredientes = _lista_textos(datos.ingredientes, "Los ingredientes deben ser una lista de textos")
        adicionales = _lista_textos(
            datos.ingredientes_adicionales, "Los ingredientes adicionales deben ser una lista de textos"
        )
        alergenos = _alergenos(datos.contiene_alergenos, datos.alergenos)
        componentes = _componentes(tipo_item, datos.componentes)
        imagen_url = _imagen_url(datos.imagen_url)
        orden = 0 if datos.orden is None else _entero_positivo(
            datos.orden, "", "El orden debe ser un entero mayor a 0"
        )
        codigos = _lista_textos(datos.etiquetas_dieta, "Las etiquetas de dieta deben ser una lista de códigos")

        try:
            # 2. Etiquetas de RESTRICCION_ALIMENTARIA (400).
            etiquetas = self._resolver_etiquetas(codigos)
            # 3. Restaurante activo (404), sin duplicado (409), combo con ítems
            #    propios (400); se guarda en el mismo paso.
            registrado = self._restaurantes.agregar_item(
                id_restaurante,
                ItemMenu(
                    nombre=nombre,
                    tipo_alimentacion="",  # HU-41 no lo pide; no cuenta para API_INT_ValidaMenu
                    estado=ESTADO_ITEM_DISPONIBLE,
                    precio=precio,
                    etiquetas_dieta=etiquetas,
                    alergenos=alergenos,
                    ingredientes=ingredientes,
                    tipo_item=tipo_item,
                    descripcion=descripcion or "",
                    ingredientes_adicionales=adicionales,
                    componentes=componentes,
                    imagen_url=imagen_url,
                    orden=orden,
                ),
            )
        except (DatosItemCartaInvalidosError, RestauranteAliadoNoEncontradoError, ItemCartaDuplicadoError):
            raise
        except Exception as error:
            raise PersistenciaItemCartaError() from error

        return ItemCartaResponse(
            mensaje=MENSAJE_ITEM_CARTA_REGISTRADO,
            data=ItemCartaData(
                id_item=registrado.id_item,
                id_restaurante=id_restaurante,
                tipo_item=registrado.tipo_item,
                nombre=registrado.nombre,
                precio=precio_json(registrado.precio),
                contiene_alergenos=registrado.contiene_alergenos,
                alergenos=list(registrado.alergenos),
                etiquetas_dieta=list(registrado.etiquetas_dieta),
                orden=registrado.orden,
                estado=registrado.estado,
            ),
        )

    def _resolver_etiquetas(self, codigos: tuple[str, ...]) -> tuple[str, ...]:
        if not codigos:
            return ()
        catalogo = {
            valor.codigo.casefold(): valor
            for valor in self._valores.listar(RESTRICCION_ALIMENTARIA)
            if valor.activo
        }
        resueltas: list[str] = []
        for codigo in codigos:
            valor = catalogo.get(codigo.casefold())
            if valor is None:
                raise DatosItemCartaInvalidosError(
                    f"La etiqueta de dieta {codigo} no existe en el catálogo de parámetros"
                )
            if valor.codigo not in resueltas:
                resueltas.append(valor.codigo)
        return tuple(resueltas)


def _entero_positivo(valor: object, mensaje_faltante: str, mensaje_invalido: str) -> int:
    if valor is None:
        raise DatosItemCartaInvalidosError(mensaje_faltante)
    if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
        raise DatosItemCartaInvalidosError(mensaje_invalido)
    return valor


def _tipo_item(valor: object) -> str:
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        raise DatosItemCartaInvalidosError("Debe indicar el tipo de ítem")
    tipo = valor.strip().upper() if isinstance(valor, str) else None
    if tipo not in TIPOS_ITEM:
        raise DatosItemCartaInvalidosError("El tipo de ítem debe ser PLATILLO, BEBIDA o COMBO")
    return tipo


def _texto(valor: object, campo: str, maximo: int, obligatorio: bool = False) -> str | None:
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        if obligatorio:
            raise DatosItemCartaInvalidosError(f"Debe indicar el {campo}")
        return None
    if not isinstance(valor, str):
        raise DatosItemCartaInvalidosError(f"El campo {campo} debe ser texto")
    texto = " ".join(valor.split())
    if len(texto) > maximo:
        articulo = "El" if campo.startswith("nombre") else "La"
        raise DatosItemCartaInvalidosError(f"{articulo} {campo} no puede superar {maximo} caracteres")
    return texto


def _precio(valor: object) -> float:
    if valor is None:
        raise DatosItemCartaInvalidosError("Debe indicar el precio")
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not valor > 0:
        raise DatosItemCartaInvalidosError("El precio debe ser mayor a 0")
    return float(valor)


def _lista_textos(valor: object, mensaje: str) -> tuple[str, ...]:
    """Lista de textos sin vacíos ni repetidos (sin importar mayúsculas)."""
    if valor is None:
        return ()
    if not isinstance(valor, (list, tuple)) or not all(isinstance(v, str) for v in valor):
        raise DatosItemCartaInvalidosError(mensaje)
    vistos: set[str] = set()
    limpios: list[str] = []
    for texto in (" ".join(v.split()) for v in valor):
        if texto and texto.casefold() not in vistos:
            vistos.add(texto.casefold())
            limpios.append(texto)
    return tuple(limpios)


def codigo_alergeno(texto: str) -> str:
    """'lácteos' -> 'LACTEOS'; 'frutos secos' -> 'FRUTOS_SECOS'."""
    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )
    return "_".join(sin_tildes.upper().split())


def _alergenos(contiene: object, valor: object) -> tuple[str, ...]:
    if contiene is None:
        raise DatosItemCartaInvalidosError("Debe indicar si el ítem contiene alérgenos comunes")
    if not isinstance(contiene, bool):
        raise DatosItemCartaInvalidosError("El campo contiene_alergenos debe ser verdadero o falso")
    textos = _lista_textos(valor, "Los alérgenos deben ser una lista de textos")
    codigos = tuple(dict.fromkeys(codigo_alergeno(t) for t in textos))
    if contiene and not codigos:
        raise DatosItemCartaInvalidosError("Si el ítem contiene alérgenos debe indicar al menos uno en alergenos")
    if not contiene and codigos:
        raise DatosItemCartaInvalidosError("Si el ítem no contiene alérgenos, la lista alergenos debe estar vacía")
    return codigos


def _componentes(tipo_item: str, valor: object) -> tuple[int, ...]:
    if valor is not None and (
        not isinstance(valor, (list, tuple))
        or not all(isinstance(v, int) and not isinstance(v, bool) and v > 0 for v in valor)
    ):
        raise DatosItemCartaInvalidosError("Los componentes deben ser una lista de identificadores de ítems")
    componentes = tuple(dict.fromkeys(valor or ()))
    if tipo_item != TIPO_ITEM_COMBO:
        if componentes:
            raise DatosItemCartaInvalidosError("Solo un ítem de tipo COMBO puede tener componentes")
        return ()
    if len(componentes) < MINIMO_COMPONENTES_COMBO:
        raise DatosItemCartaInvalidosError(
            "Un combo debe incluir al menos dos ítems existentes del restaurante en componentes"
        )
    return componentes


def _imagen_url(valor: object) -> str | None:
    url = _texto(valor, "URL de la imagen", MAX_URL)
    if url is not None and (" " in url or not url.lower().startswith(("http://", "https://"))):
        raise DatosItemCartaInvalidosError("La URL de la imagen debe comenzar con http:// o https://")
    return url
