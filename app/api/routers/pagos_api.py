import json
from dataclasses import asdict

from fastapi import APIRouter, Body, Depends, Request, status

from app.api.dependencies.autorizacion import autenticar_jwt
from app.api.dependencies.pagos import obtener_caso_confirmar_pago, obtener_caso_procesar_pago
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.pagos import (
    ErrorPagoResponseSchema,
    ProcesarPagoRequest,
    ResultadoWebhookDataSchema,
    ResultadoWebhookResponseSchema,
    TransaccionPagoDataSchema,
    TransaccionPagoResponseSchema,
)
from app.domain.exceptions.pagos import (
    DatosPagoInvalidosError,
    EventoPagoInvalidoError,
    FirmaEventoInvalidaError,
    PagoEnProcesoError,
    PagoYaAprobadoError,
    PasarelaNoDisponibleError,
    PersistenciaPagoError,
    PrecioNoDisponibleError,
    ReservaNoPagableError,
    TransaccionNoEncontradaError,
)
from app.domain.exceptions.reserva import ReservaNoEncontradaError
from app.domain.models.pagos import ProcesarPagoCreate
from app.services.use_cases.confirmar_pago_webhook import ConfirmarPagoWebhookUseCase
from app.services.use_cases.procesar_pago import ProcesarPagoUseCase


router = APIRouter(prefix="/api/v1/pagos", tags=["Pagos"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorPagoResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


_CODIGOS = (
    (DatosPagoInvalidosError, status.HTTP_400_BAD_REQUEST),
    (EventoPagoInvalidoError, status.HTTP_400_BAD_REQUEST),
    (FirmaEventoInvalidaError, status.HTTP_401_UNAUTHORIZED),
    (ReservaNoEncontradaError, status.HTTP_404_NOT_FOUND),
    (TransaccionNoEncontradaError, status.HTTP_404_NOT_FOUND),
    (PagoYaAprobadoError, status.HTTP_409_CONFLICT),
    (PagoEnProcesoError, status.HTTP_409_CONFLICT),
    (ReservaNoPagableError, status.HTTP_409_CONFLICT),
    (PrecioNoDisponibleError, status.HTTP_409_CONFLICT),
    (PasarelaNoDisponibleError, status.HTTP_503_SERVICE_UNAVAILABLE),
    (PersistenciaPagoError, status.HTTP_503_SERVICE_UNAVAILABLE),
)


def _responder_error(error: Exception) -> JSONResponse:
    for tipo, codigo in _CODIGOS:
        if isinstance(error, tipo):
            return api_error_response(codigo, str(error), traducir=False)
    raise error


@router.post(
    "/procesar",
    response_model=TransaccionPagoResponseSchema,
    summary="Procesar pago de la reserva",
    description=(
        "Cobra la reserva a través de la pasarela (**API_Payment_Wompi**, "
        "TEC-06) y deja la transacción **PENDIENTE** hasta que la pasarela "
        "confirme el resultado por el webhook.\n\n"
        "**Entrada:** `id_reserva` y `token_pago` (generado por la "
        "pasarela). El monto **no se recibe**: lo calcula el backend con "
        "API_INT_CosteoTotal (precio publicado del paquete por viajero).\n\n"
        "**Salida:** `id_transaccion`, `id_reserva`, `monto`, `moneda`, "
        "`metodo_pago`, `estado` y `referencia`.\n\n"
        "**Reglas:** la reserva debe ser del cliente (404), estar "
        "PENDIENTE_PAGO, con su cupo aún retenido (NEW-05) y con método de "
        "pago elegido (HU-57). Una reserva con un pago APROBADO responde 409 "
        "(evita cobros dobles), igual que una con un pago aún PENDIENTE. "
        "Después de un rechazo se puede reintentar con una nueva referencia.\n\n"
        "**Seguridad:** requiere un JWT válido."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": TransaccionPagoResponseSchema,
            "description": "Pago enviado; falta la confirmación de la pasarela.",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Pago enviado a la pasarela. Estamos esperando la confirmación",
                        "data": {
                            "id_transaccion": "TX-880012",
                            "id_reserva": 9001,
                            "monto": 23205000,
                            "moneda": "COP",
                            "metodo_pago": "PSE",
                            "estado": "PENDIENTE",
                            "referencia": "RES-9001-1",
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Falta la reserva o el token de pago.", "Debe indicar la reserva y el token de pago"
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc("Token JWT requerido o inválido.", "Authentication is required"),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "La reserva no existe o es de otro cliente.", "No existe una reserva con el identificador indicado"
        ),
        status.HTTP_409_CONFLICT: _error_doc(
            "Ya pagada, con un pago en proceso, cancelada, vencida o sin método de pago.",
            "La reserva ya tiene un pago aprobado",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos o la pasarela no están disponibles.", "No fue posible procesar el pago"
        ),
    },
)
def procesar_pago(
    solicitud: ProcesarPagoRequest | None = Body(default=None),
    claims: dict = Depends(autenticar_jwt),
    caso: ProcesarPagoUseCase = Depends(obtener_caso_procesar_pago),
) -> TransaccionPagoResponseSchema | JSONResponse:
    datos = ProcesarPagoCreate(**solicitud.model_dump()) if solicitud else ProcesarPagoCreate()
    try:
        respuesta = caso.ejecutar(int(claims["sub"]), datos)
    except Exception as error:
        return _responder_error(error)
    return TransaccionPagoResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=TransaccionPagoDataSchema(**asdict(respuesta.data)),
    )


@router.post(
    "/webhook",
    response_model=ResultadoWebhookResponseSchema,
    summary="Webhook de la pasarela de pagos",
    description=(
        "Lo llama la pasarela (API_Payment_Wompi) con el resultado de la "
        "transacción; no lleva JWT.\n\n"
        "**Entrada:** evento `transaction.updated` de Wompi: "
        "`data.transaction` (`id`, `status`, `amount_in_cents`, "
        "`reference`), `signature` (`properties`, `checksum`) y "
        "`timestamp`.\n\n"
        "**Firma:** `checksum` = SHA-256 de los valores de "
        "`signature.properties` + `timestamp` + secreto de eventos "
        "(`WOMPI_EVENTS_SECRET`). Sin firma válida responde 401.\n\n"
        "**Reglas:** APPROVED deja la transacción APROBADA, la reserva PAGADA "
        "y emite el QR (API_INT_NotificaReserva). DECLINED, VOIDED o ERROR la "
        "dejan RECHAZADA y activan la alerta de HU-56. Es **idempotente**: un "
        "evento repetido, o uno tardío sobre un estado final, responde 200 "
        "sin cambiar nada."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": ResultadoWebhookResponseSchema,
            "description": "Evento procesado (o ya procesado antes).",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Evento de la pasarela procesado",
                        "data": {
                            "id_transaccion": "TX-880012",
                            "estado_transaccion": "APROBADA",
                            "estado_reserva": "PAGADA",
                            "codigo_qr": "QR-RES-9001-3F2A9C1B7D4E",
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Evento mal formado o con datos que no coinciden.",
            "El monto del evento no coincide con el de la transacción",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "La firma del evento no es válida.", "La firma del evento de la pasarela no es válida"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "La transacción no existe.", "No existe una transacción con el identificador indicado"
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.", "No fue posible procesar el pago"
        ),
    },
)
async def webhook_pagos(
    request: Request,
    caso: ConfirmarPagoWebhookUseCase = Depends(obtener_caso_confirmar_pago),
) -> ResultadoWebhookResponseSchema | JSONResponse:
    try:
        evento = json.loads(await request.body() or b"null")
    except ValueError:
        return api_error_response(400, "El cuerpo del evento debe ser un objeto JSON", traducir=False)
    try:
        resultado = caso.ejecutar(evento)
    except Exception as error:
        return _responder_error(error)
    return ResultadoWebhookResponseSchema(
        success=True,
        message=resultado.mensaje,
        data=ResultadoWebhookDataSchema(
            id_transaccion=resultado.id_transaccion,
            estado_transaccion=resultado.estado,
            estado_reserva=resultado.estado_reserva,
            codigo_qr=resultado.codigo_qr,
        ),
    )
