from dataclasses import asdict

from fastapi import APIRouter, Body, Depends, Path, Query, status

from app.api.dependencies.alimentacion import (
    obtener_caso_actualizar_disponibilidad_item,
    obtener_caso_consultar_menu,
    obtener_caso_registrar_item_carta,
)
from app.api.dependencies.autorizacion import autenticar_jwt, autorizar_administrador_jwt
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.menu_restaurante import (
    CartaRestauranteDataSchema,
    CartaRestauranteResponseSchema,
    ActualizarDisponibilidadItemRequest,
    DisponibilidadItemDataSchema,
    DisponibilidadItemResponseSchema,
    ErrorCartaRestauranteResponseSchema,
    ErrorDisponibilidadItemResponseSchema,
    ErrorItemCartaResponseSchema,
    ItemCartaDataSchema,
    ItemCartaResponseSchema,
    RegistrarItemCartaRequest,
)
from app.domain.exceptions.alimentacion_paquete import RestauranteNoEncontradoError
from app.domain.exceptions.menu_restaurante import (
    DatosMenuInvalidosError,
    EtiquetaDietaInexistenteError,
    PersistenciaMenuError,
)
from app.domain.exceptions.disponibilidad_item import (
    DatosDisponibilidadInvalidosError,
    ItemCartaNoEncontradoError,
    PersistenciaDisponibilidadError,
)
from app.domain.exceptions.item_carta import (
    DatosItemCartaInvalidosError,
    ItemCartaDuplicadoError,
    PersistenciaItemCartaError,
    RestauranteAliadoNoEncontradoError,
)
from app.domain.models.item_carta import RegistrarItemCartaCreate
from app.services.use_cases.actualizar_disponibilidad_item import ActualizarDisponibilidadItemUseCase
from app.services.use_cases.consultar_menu_restaurante import ConsultarMenuRestauranteUseCase
from app.services.use_cases.registrar_item_carta import RegistrarItemCartaUseCase


router = APIRouter(prefix="/api/v1/alimentacion", tags=["Alimentación"])


def _error_doc(descripcion: str, mensaje: str, modelo: type = ErrorCartaRestauranteResponseSchema) -> dict:
    return {
        "model": modelo,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


_ITEM_EJEMPLO = {
    "id_item": 1031,
    "nombre": "Ensalada de quinua",
    "precio": 18000,
    "etiquetas_dieta": [{"codigo": "VEGETARIANA", "nombre": "Vegetariana"}],
    "alergenos": [],
}


@router.get(
    "/menu",
    response_model=CartaRestauranteResponseSchema,
    summary="Consultar carta con etiquetas de dieta",
    description=(
        "Ayuda al cliente a elegir con seguridad los platillos aptos para su "
        "dieta.\n\n"
        "**Entrada (query):** `id_restaurante` (obligatorio) y `etiqueta` "
        "(opcional; código de RESTRICCION_ALIMENTARIA, p. ej. VEGETARIANA).\n\n"
        "**Salida:** `id_restaurante`, `etiqueta_filtro`, `total_items` e "
        "`items[id_item, nombre, precio, etiquetas_dieta[codigo, nombre], "
        "alergenos]`.\n\n"
        "Solo se muestran ítems **DISPONIBLES** de un restaurante activo; los "
        "pausados (HU-45) o agotados no aparecen. Con `etiqueta` se devuelven "
        "solo los ítems que la tienen. Sin resultados se responde 200 con "
        "lista vacía, `success: false` y `errorCode: NO_RESULTS`.\n\n"
        "**Seguridad:** requiere un JWT válido."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": CartaRestauranteResponseSchema,
            "description": "Carta del restaurante (puede no haber platillos).",
            "content": {
                "application/json": {
                    "examples": {
                        "con_resultados": {
                            "summary": "Platillos vegetarianos",
                            "value": {
                                "mensaje": "Consulta de carta con etiquetas de dieta exitosa",
                                "data": {"id_restaurante": 12, "etiqueta_filtro": "VEGETARIANA", "total_items": 1, "items": [_ITEM_EJEMPLO]},
                                "success": True,
                            },
                        },
                        "sin_resultados": {
                            "summary": "Ningún platillo con la etiqueta",
                            "value": {
                                "mensaje": "No existen platillos con la etiqueta indicada en el restaurante",
                                "data": {"id_restaurante": 12, "etiqueta_filtro": "VEGETARIANA", "total_items": 0, "items": []},
                                "success": False,
                            },
                        },
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Etiqueta inexistente en RESTRICCION_ALIMENTARIA o falta id_restaurante.",
            "La etiqueta de dieta indicada no existe en el catálogo de parámetros",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El restaurante no existe o está inactivo.",
            "No existe un restaurante activo con el identificador indicado",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible consultar la carta del restaurante",
        ),
    },
)
def consultar_menu(
    # Texto para responder 400 con mensaje propio en vez del 422 genérico.
    id_restaurante: str | None = Query(
        None,
        description="Obligatorio. Restaurante aliado activo.",
        json_schema_extra={"type": "integer", "example": 12},
    ),
    etiqueta: str | None = Query(
        None,
        description="Opcional. Código de RESTRICCION_ALIMENTARIA (p. ej. VEGETARIANA).",
        examples=["VEGETARIANA"],
    ),
    _: dict = Depends(autenticar_jwt),
    caso: ConsultarMenuRestauranteUseCase = Depends(obtener_caso_consultar_menu),
) -> CartaRestauranteResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_restaurante, etiqueta)
    except (DatosMenuInvalidosError, EtiquetaDietaInexistenteError) as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except RestauranteNoEncontradoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except PersistenciaMenuError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return CartaRestauranteResponseSchema(
        success=respuesta.success,
        message=respuesta.mensaje,
        errorCode=None if respuesta.success else "NO_RESULTS",
        data=CartaRestauranteDataSchema(**asdict(respuesta.data)),
    )


def _error_registro(descripcion: str, mensaje: str) -> dict:
    return _error_doc(descripcion, mensaje, ErrorItemCartaResponseSchema)


@router.post(
    "/menu",
    response_model=ItemCartaResponseSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar ítem en la carta del restaurante",
    description=(
        "Alimenta la carta que consultan los clientes (HU-43) y que luego se "
        "vincula a los paquetes turísticos.\n\n"
        "**Entrada:** `id_restaurante`, `tipo_item` (PLATILLO | BEBIDA | "
        "COMBO), `nombre`, `descripcion`, `precio`, `ingredientes`, "
        "`ingredientes_adicionales`, `contiene_alergenos`, `alergenos`, "
        "`etiquetas_dieta`, `componentes`, `imagen_url` y `orden`.\n\n"
        "**Salida:** `id_item`, `id_restaurante`, `tipo_item`, `nombre`, "
        "`precio`, `contiene_alergenos`, `alergenos`, `etiquetas_dieta`, "
        "`orden` y `estado` (DISPONIBLE).\n\n"
        "**Reglas:** el restaurante debe existir y estar activo (404). "
        "`contiene_alergenos` es obligatorio; si es true, `alergenos` trae al "
        "menos un valor (se guardan como códigos: \"lácteos\" → LACTEOS), y "
        "si es false, la lista va vacía. `precio` mayor a 0. "
        "`etiquetas_dieta` son códigos activos de RESTRICCION_ALIMENTARIA. Un "
        "COMBO referencia al menos dos ítems del mismo restaurante en "
        "`componentes`; los demás tipos no llevan componentes. No puede haber "
        "dos ítems con el mismo nombre y tipo en el restaurante (409). El ítem "
        "se ubica en la posición `orden` (los siguientes bajan un lugar); sin "
        "`orden`, o con uno mayor al tamaño de la carta, queda de último.\n\n"
        "**Seguridad:** requiere JWT con rol **Administrador**."
    ),
    responses={
        status.HTTP_201_CREATED: {
            "model": ItemCartaResponseSchema,
            "description": "Ítem registrado en estado DISPONIBLE.",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Ítem de carta registrado exitosamente",
                        "data": {
                            "id_item": 1024,
                            "id_restaurante": 12,
                            "tipo_item": "PLATILLO",
                            "nombre": "Bandeja paisa",
                            "precio": 32000,
                            "contiene_alergenos": True,
                            "alergenos": ["LACTEOS"],
                            "etiquetas_dieta": [],
                            "orden": 3,
                            "estado": "DISPONIBLE",
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_registro(
            "Falta un campo obligatorio o tiene un valor inválido.",
            "Debe indicar si el ítem contiene alérgenos comunes",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_registro(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_403_FORBIDDEN: _error_registro(
            "Se requiere rol Administrador.", "Administrator access is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_registro(
            "El restaurante no existe o está inactivo.",
            "No existe un restaurante aliado activo con el identificador indicado",
        ),
        status.HTTP_409_CONFLICT: _error_registro(
            "Ya hay un ítem con el mismo nombre y tipo en el restaurante.",
            "Ya existe un ítem con el mismo nombre y tipo en el restaurante",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_registro(
            "La base de datos no está disponible.", "No fue posible registrar el ítem en la carta"
        ),
    },
)
def registrar_item_carta(
    _: None = Depends(autorizar_administrador_jwt),
    caso: RegistrarItemCartaUseCase = Depends(obtener_caso_registrar_item_carta),
    # Opcional: sin cuerpo también responde 400 con el campo que falta.
    solicitud: RegistrarItemCartaRequest | None = Body(default=None),
) -> ItemCartaResponseSchema | JSONResponse:
    datos = RegistrarItemCartaCreate(**solicitud.model_dump()) if solicitud else RegistrarItemCartaCreate()
    try:
        respuesta = caso.ejecutar(datos)
    except DatosItemCartaInvalidosError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except RestauranteAliadoNoEncontradoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except ItemCartaDuplicadoError as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except PersistenciaItemCartaError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return ItemCartaResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=ItemCartaDataSchema(**asdict(respuesta.data)),
    )


def _error_disponibilidad(descripcion: str, mensaje: str) -> dict:
    return _error_doc(descripcion, mensaje, ErrorDisponibilidadItemResponseSchema)


@router.patch(
    "/menu/{id_item}/disponibilidad",
    response_model=DisponibilidadItemResponseSchema,
    summary="Controlar disponibilidad de un ítem de la carta",
    description=(
        "Evita que se pidan productos agotados y permite reactivarlos cuando "
        "se restablece el insumo.\n\n"
        "**Entrada:** `id_item` (ruta), `disponible` (obligatorio, booleano) y "
        "`motivo` (opcional).\n\n"
        "**Salida:** `id_item`, `nombre`, `disponible`, `estado` (DISPONIBLE | "
        "PAUSADO), `motivo` y `fecha_actualizacion` (ISO 8601, hora de "
        "Colombia).\n\n"
        "`disponible: false` pausa el ítem y `true` lo reactiva. Un ítem "
        "PAUSADO no aparece en la carta del cliente (HU-43) ni puede agregarse "
        "a un pedido nuevo ni confirmarse en un borrador (NEW-06); los pedidos "
        "ya confirmados no cambian. Si el ítem ya tiene el estado pedido se "
        "responde 200 sin cambios (y no se reemplaza el motivo).\n\n"
        "**Seguridad:** requiere JWT con rol **Administrador**."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": DisponibilidadItemResponseSchema,
            "description": "Disponibilidad actualizada (o sin cambios si ya la tenía).",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Disponibilidad del ítem actualizada exitosamente",
                        "data": {
                            "id_item": 1024,
                            "nombre": "Bandeja paisa",
                            "disponible": False,
                            "estado": "PAUSADO",
                            "motivo": "Insumo agotado",
                            "fecha_actualizacion": "2026-10-25T14:30:00-05:00",
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_disponibilidad(
            "Identificador inválido o disponible faltante o no booleano.",
            "El campo disponible es obligatorio y debe ser verdadero o falso",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_disponibilidad(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_403_FORBIDDEN: _error_disponibilidad(
            "Se requiere rol Administrador.", "Administrator access is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_disponibilidad(
            "El ítem no existe.", "No existe un ítem de carta con el identificador indicado"
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_disponibilidad(
            "La base de datos no está disponible.", "No fue posible actualizar la disponibilidad del ítem"
        ),
    },
)
def actualizar_disponibilidad_item(
    id_item: str = Path(
        ...,
        description="Identificador entero positivo del ítem de la carta.",
        json_schema_extra={"type": "integer"},
    ),
    _: None = Depends(autorizar_administrador_jwt),
    caso: ActualizarDisponibilidadItemUseCase = Depends(obtener_caso_actualizar_disponibilidad_item),
    # Opcional: sin cuerpo también responde el 400 de disponible.
    solicitud: ActualizarDisponibilidadItemRequest | None = Body(default=None),
) -> DisponibilidadItemResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(
            id_item,
            solicitud.disponible if solicitud else None,
            solicitud.motivo if solicitud else None,
        )
    except DatosDisponibilidadInvalidosError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except ItemCartaNoEncontradoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except PersistenciaDisponibilidadError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return DisponibilidadItemResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=DisponibilidadItemDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
