from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.alimentacion import (
    obtener_caso_confirmar_pedido,
    obtener_caso_registrar_pedido,
    obtener_caso_registrar_preferencias,
)
from app.api.dependencies.autorizacion import autenticar_jwt
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.pedido import (
    ErrorPedidoResponseSchema,
    PedidoDataSchema,
    PedidoResponseSchema,
    RegistrarPedidoRequest,
)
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
from app.api.schemas.preferencias_pedido import (
    ErrorPreferenciasPedidoResponseSchema,
    PreferenciasPedidoDataSchema,
    PreferenciasPedidoResponseSchema,
    RegistrarPreferenciasRequest,
)
from app.domain.models.pedido import PedidoResponse, RegistrarPedidoCreate
from app.domain.models.preferencias_pedido import RegistrarPreferenciasCreate
from app.services.use_cases.registrar_pedido import ConfirmarPedidoUseCase, RegistrarPedidoUseCase
from app.services.use_cases.registrar_preferencias_pedido import RegistrarPreferenciasPedidoUseCase


router = APIRouter(prefix="/api/v1/alimentacion/pedidos", tags=["Alimentación"])

_PEDIDO_EJEMPLO = {
    "id_pedido": 5071,
    "id_restaurante": 12,
    "estado": "BORRADOR",
    "items": [{"id_item": 1024, "nombre": "Bandeja paisa", "cantidad": 2, "precio_unitario": 32000}],
    "total": 64000,
}


def _error_doc(descripcion: str, mensaje: str, modelo: type = ErrorPedidoResponseSchema) -> dict:
    return {
        "model": modelo,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


def _exito_doc(descripcion: str, mensaje: str, pedido: dict) -> dict:
    return {
        "model": PedidoResponseSchema,
        "description": descripcion,
        "content": {"application/json": {"example": {"mensaje": mensaje, "data": pedido, "success": True}}},
    }


_ERROR_401 = _error_doc("Token JWT requerido o inválido.", "Authentication is required")
_ERROR_409_ITEM = _error_doc(
    "Un ítem está PAUSADO (HU-45) o AGOTADO.",
    "Uno de los ítems seleccionados no está disponible: el ítem 1032 está PAUSADO",
)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=PedidoResponseSchema,
    summary="Registrar pedido de restaurante",
    description=(
        "Genera el pedido sobre el que el cliente registra sus preferencias "
        "(HU-42) y que luego confirma.\n\n"
        "**Entrada:** `id_restaurante`, `items[id_item, cantidad]` e "
        "`id_reserva` (opcional; si se indica, debe ser una reserva del "
        "cliente no cancelada).\n\n"
        "**Salida:** `id_pedido`, `id_restaurante`, `estado`, "
        "`items[id_item, nombre, cantidad, precio_unitario]` y `total`.\n\n"
        "**Reglas:** el restaurante debe estar activo (404). Cada ítem debe "
        "ser de su carta (400) y estar DISPONIBLE (409 si está PAUSADO o "
        "AGOTADO). Cada cantidad es un entero mayor a 0. `precio_unitario` es "
        "el precio especial vigente (HU-44) o el regular, y `total` es la suma "
        "de cantidad por precio_unitario. El pedido queda en **BORRADOR**; se "
        "confirma con PATCH `/{id_pedido}/confirmacion`.\n\n"
        "**Seguridad:** requiere un JWT válido; el pedido queda a nombre del "
        "usuario autenticado."
    ),
    responses={
        status.HTTP_201_CREATED: _exito_doc(
            "Pedido creado en BORRADOR.", "Pedido creado exitosamente en estado borrador", _PEDIDO_EJEMPLO
        ),
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Pedido sin ítems, cantidades inválidas o ítem de otro restaurante.",
            "El pedido debe incluir al menos un ítem con cantidad mayor a 0",
        ),
        status.HTTP_401_UNAUTHORIZED: _ERROR_401,
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El restaurante no existe o está inactivo, o la reserva no es del cliente.",
            "No existe un restaurante aliado activo con el identificador indicado",
        ),
        status.HTTP_409_CONFLICT: _ERROR_409_ITEM,
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.", "No fue posible registrar el pedido"
        ),
    },
)
def registrar_pedido(
    solicitud: RegistrarPedidoRequest,
    claims: dict = Depends(autenticar_jwt),
    caso: RegistrarPedidoUseCase = Depends(obtener_caso_registrar_pedido),
) -> PedidoResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(int(claims["sub"]), RegistrarPedidoCreate(**solicitud.model_dump()))
    except Exception as error:
        return _responder_error(error)
    return _respuesta(respuesta)


@router.patch(
    "/{id_pedido}/confirmacion",
    response_model=PedidoResponseSchema,
    summary="Confirmar pedido de restaurante",
    description=(
        "Pasa un pedido propio de **BORRADOR** a **CONFIRMADO**. Desde ese "
        "momento ya no admite cambios (HU-42 responde 409).\n\n"
        "**Entrada:** `id_pedido` (ruta). **Salida:** el pedido con "
        "`estado: CONFIRMADO`.\n\n"
        "Se vuelve a revisar que los ítems sigan DISPONIBLES (409 si uno se "
        "pausó después de armar el pedido). Un pedido de otro cliente "
        "responde 404 igual que uno inexistente.\n\n"
        "**Seguridad:** requiere un JWT válido."
    ),
    responses={
        status.HTTP_200_OK: _exito_doc(
            "Pedido confirmado.", "Pedido confirmado exitosamente", {**_PEDIDO_EJEMPLO, "estado": "CONFIRMADO"}
        ),
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Identificador inválido.", "El identificador del pedido no es válido"
        ),
        status.HTTP_401_UNAUTHORIZED: _ERROR_401,
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El pedido no existe o es de otro cliente.",
            "No existe un pedido del cliente con el identificador indicado",
        ),
        status.HTTP_409_CONFLICT: _error_doc(
            "El pedido ya estaba confirmado o un ítem dejó de estar disponible.",
            "El pedido ya fue confirmado y no admite cambios",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.", "No fue posible confirmar el pedido"
        ),
    },
)
def confirmar_pedido(
    id_pedido: str = Path(
        ...,
        description="Identificador entero positivo del pedido.",
        json_schema_extra={"type": "integer"},
    ),
    claims: dict = Depends(autenticar_jwt),
    caso: ConfirmarPedidoUseCase = Depends(obtener_caso_confirmar_pedido),
) -> PedidoResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_pedido, int(claims["sub"]))
    except Exception as error:
        return _responder_error(error)
    return _respuesta(respuesta)


def _error_pref(descripcion: str, mensaje: str) -> dict:
    return _error_doc(descripcion, mensaje, ErrorPreferenciasPedidoResponseSchema)


@router.put(
    "/{id_pedido}/preferencias",
    response_model=PreferenciasPedidoResponseSchema,
    summary="Registrar preferencias del pedido",
    description=(
        "Personaliza un platillo del pedido según los gustos, restricciones "
        "y alergias del cliente.\n\n"
        "**Entrada:** `id_pedido` (ruta), `id_item` (platillo del pedido), "
        "`ingredientes_excluidos`, `ingredientes_agregados` y `alergias` "
        "(opcional).\n\n"
        "**Salida:** `id_pedido`, `id_item`, `ingredientes_excluidos`, "
        "`ingredientes_agregados`, `alergias`, `advertencias` y "
        "`estado_pedido`.\n\n"
        "**Reglas:** el pedido debe ser del cliente (404) y estar en "
        "**BORRADOR** (409 si ya se confirmó). Solo se excluyen ingredientes "
        "del platillo y solo se agregan los adicionales definidos en la carta "
        "del restaurante (400); se comparan sin importar tildes ni "
        "mayúsculas. Si una alergia coincide con un alérgeno del platillo, se "
        "avisa en `advertencias` (no impide guardar). Cada llamada reemplaza "
        "las preferencias anteriores de ese platillo.\n\n"
        "**Seguridad:** requiere un JWT válido."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": PreferenciasPedidoResponseSchema,
            "description": "Preferencias registradas.",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Preferencias del pedido registradas exitosamente",
                        "data": {
                            "id_pedido": 5071,
                            "id_item": 1024,
                            "ingredientes_excluidos": ["Chicharrón"],
                            "ingredientes_agregados": ["Aguacate"],
                            "alergias": ["MANI"],
                            "advertencias": [],
                            "estado_pedido": "BORRADOR",
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_pref(
            "Ingrediente que no es del platillo, adicional no definido o datos inválidos.",
            "El ingrediente a excluir no pertenece al platillo seleccionado: Langosta",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_pref("Token JWT requerido o inválido.", "Authentication is required"),
        status.HTTP_404_NOT_FOUND: _error_pref(
            "El pedido no existe o es de otro cliente.", "No existe el pedido indicado para el cliente autenticado"
        ),
        status.HTTP_409_CONFLICT: _error_pref(
            "El pedido ya fue confirmado.", "El pedido ya fue confirmado y no admite cambios"
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_pref(
            "La base de datos no está disponible.", "No fue posible registrar las preferencias del pedido"
        ),
    },
)
def registrar_preferencias(
    solicitud: RegistrarPreferenciasRequest,
    id_pedido: str = Path(
        ...,
        description="Identificador entero positivo del pedido.",
        json_schema_extra={"type": "integer"},
    ),
    claims: dict = Depends(autenticar_jwt),
    caso: RegistrarPreferenciasPedidoUseCase = Depends(obtener_caso_registrar_preferencias),
) -> PreferenciasPedidoResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_pedido, int(claims["sub"]), RegistrarPreferenciasCreate(**solicitud.model_dump()))
    except Exception as error:
        return _responder_error(error)
    return PreferenciasPedidoResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=PreferenciasPedidoDataSchema(**asdict(respuesta.data)),
    )


_CODIGOS = (
    (DatosPedidoInvalidosError, status.HTTP_400_BAD_REQUEST),
    (RestauranteActivoNoEncontradoError, status.HTTP_404_NOT_FOUND),
    (ReservaPedidoNoEncontradaError, status.HTTP_404_NOT_FOUND),
    (PedidoNoEncontradoError, status.HTTP_404_NOT_FOUND),
    (ItemNoDisponibleError, status.HTTP_409_CONFLICT),
    (ReservaPedidoCanceladaError, status.HTTP_409_CONFLICT),
    (PedidoNoModificableError, status.HTTP_409_CONFLICT),
    (PersistenciaPedidoError, status.HTTP_503_SERVICE_UNAVAILABLE),
)


def _responder_error(error: Exception) -> JSONResponse:
    for tipo, codigo in _CODIGOS:
        if isinstance(error, tipo):
            return api_error_response(codigo, str(error), traducir=False)
    raise error


def _respuesta(respuesta: PedidoResponse) -> PedidoResponseSchema:
    return PedidoResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=PedidoDataSchema(**asdict(respuesta.data)),
    )
