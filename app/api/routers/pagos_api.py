import json
from dataclasses import asdict

from fastapi import APIRouter, Body, Depends, Path, Query, Request, status

from app.api.dependencies.autorizacion import autenticar_jwt
from app.api.dependencies.pagos import (
    obtener_caso_confirmar_pago,
    obtener_caso_estado_transaccion,
    obtener_caso_procesar_pago,
    obtener_caso_recibos_pago,
)
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.pagos import (
    EstadoTransaccionDataSchema,
    EstadoTransaccionResponseSchema,
    RecibosPagoDataSchema,
    RecibosPagoResponseSchema,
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
from app.domain.exceptions.estado_transaccion import (
    IdentificadorTransaccionInvalidoError,
    PersistenciaEstadoTransaccionError,
    TransaccionDelClienteNoEncontradaError,
)
from app.domain.exceptions.recibos_pago import (
    ParametroPaginacionRecibosInvalidoError,
    PersistenciaRecibosPagoError,
)
from app.domain.exceptions.reserva import ReservaNoEncontradaError
from app.domain.models.pagos import ProcesarPagoCreate
from app.services.use_cases.confirmar_pago_webhook import ConfirmarPagoWebhookUseCase
from app.services.use_cases.consultar_estado_transaccion import ConsultarEstadoTransaccionUseCase
from app.services.use_cases.consultar_recibos_pago import ConsultarRecibosPagoUseCase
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


_RECIBO_EJEMPLO = {
    "numero_recibo": "REC-2027-0001",
    "id_transaccion": "TX-880012",
    "id_reserva": 9001,
    "fecha_pago": "2026-10-25T20:40:00-05:00",
    "monto": 23205000,
    "metodo_pago": "PSE",
}


@router.get(
    "/recibos",
    response_model=RecibosPagoResponseSchema,
    summary="Consultar recibos de pago",
    description=(
        "Le da al cliente comprobante de sus pagos.\n\n"
        "**Entrada (query, opcionales):** `pagina` (por defecto 1) y `tamano` "
        "(por defecto 10), enteros mayores a 0.\n\n"
        "**Salida:** `pagina`, `total` (recibos en todas las páginas) y "
        "`recibos[numero_recibo, id_transaccion, id_reserva, fecha_pago, "
        "monto, metodo_pago]`.\n\n"
        "Solo se incluyen las transacciones **APROBADA** de las reservas del "
        "cliente autenticado (nunca las de otro usuario), ordenadas por "
        "`fecha_pago` del más reciente al más antiguo. El número de recibo "
        "se asigna cuando la pasarela aprueba el pago (HU-58). Si el cliente "
        "no tiene recibos se responde 200 con lista vacía, `success: false` y "
        "`errorCode: NO_RESULTS`.\n\n"
        "**Seguridad:** requiere un JWT válido."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": RecibosPagoResponseSchema,
            "description": "Recibos del cliente (puede no tener ninguno).",
            "content": {
                "application/json": {
                    "examples": {
                        "con_recibos": {
                            "summary": "Un pago aprobado",
                            "value": {
                                "mensaje": "Consulta de recibos exitosa",
                                "data": {"pagina": 1, "total": 1, "recibos": [_RECIBO_EJEMPLO]},
                                "success": True,
                            },
                        },
                        "sin_recibos": {
                            "summary": "Cliente sin pagos aprobados",
                            "value": {
                                "mensaje": "No existen recibos de pago para el cliente",
                                "data": {"pagina": 1, "total": 0, "recibos": []},
                                "success": False,
                            },
                        },
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "pagina o tamano no son enteros mayores a 0.", "El parámetro pagina debe ser un entero mayor a 0"
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc("Token JWT requerido o inválido.", "Authentication is required"),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.", "No fue posible consultar los recibos de pago"
        ),
    },
)
def consultar_recibos_pago(
    # Texto para responder 400 con mensaje propio en vez del 422 genérico.
    pagina: str | None = Query(
        None, description="Opcional. Entero mayor a 0 (por defecto 1).", json_schema_extra={"type": "integer", "example": 1}
    ),
    tamano: str | None = Query(
        None, description="Opcional. Entero mayor a 0 (por defecto 10).", json_schema_extra={"type": "integer", "example": 10}
    ),
    claims: dict = Depends(autenticar_jwt),
    caso: ConsultarRecibosPagoUseCase = Depends(obtener_caso_recibos_pago),
) -> RecibosPagoResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(int(claims["sub"]), pagina, tamano)
    except ParametroPaginacionRecibosInvalidoError as error:
        return api_error_response(status.HTTP_400_BAD_REQUEST, str(error), traducir=False)
    except PersistenciaRecibosPagoError as error:
        return api_error_response(status.HTTP_503_SERVICE_UNAVAILABLE, str(error), traducir=False)

    return RecibosPagoResponseSchema(
        success=respuesta.success,
        message=respuesta.mensaje,
        errorCode=None if respuesta.success else "NO_RESULTS",
        data=RecibosPagoDataSchema(**asdict(respuesta.data)),
    )


@router.get(
    "/{id_transaccion}/estado",
    response_model=EstadoTransaccionResponseSchema,
    summary="Consultar estado y alerta de la transacción",
    description=(
        "Avisa al cliente que su pago no se completó y si puede reintentarlo.\n\n"
        "**Entrada:** `id_transaccion` (ruta; letras, dígitos, guion o guion "
        "bajo).\n\n"
        "**Salida:** `id_transaccion`, `id_reserva`, `estado`, "
        "`motivo_rechazo`, `cupo_liberado`, `notificacion_enviada` y "
        "`puede_reintentar`.\n\n"
        "**Relación con el webhook de pagos (HU-58):** cuando la pasarela "
        "rechaza el pago, el webhook guarda el motivo que informa (por "
        "ejemplo, fondos insuficientes), libera el cupo retenido de la "
        "reserva (NEW-05) y avisa al cliente por correo y SMS "
        "(API_Twilio_SMS, TEC-07) **una sola vez**. Este endpoint solo "
        "informa lo registrado. Al reintentar el pago (`POST "
        "/pagos/procesar`) el cupo se vuelve a retener si aún hay. La "
        "interfaz muestra la alerta en rojo.\n\n"
        "**Seguridad:** requiere un JWT válido; solo el dueño de la reserva "
        "ve la transacción (404 si es de otro cliente)."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": EstadoTransaccionResponseSchema,
            "description": "Estado de la transacción.",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Consulta del estado de la transacción exitosa",
                        "data": {
                            "id_transaccion": "TX-880012",
                            "id_reserva": 9001,
                            "estado": "RECHAZADA",
                            "motivo_rechazo": "Fondos insuficientes",
                            "cupo_liberado": True,
                            "notificacion_enviada": True,
                            "puede_reintentar": True,
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Identificador con formato inválido.", "El identificador de la transacción no es válido"
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc("Token JWT requerido o inválido.", "Authentication is required"),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "La transacción no existe o es de otro cliente.",
            "No existe una transacción del cliente con el identificador indicado",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.", "No fue posible consultar el estado de la transacción"
        ),
    },
)
def consultar_estado_transaccion(
    id_transaccion: str = Path(..., description="Identificador de la transacción en la pasarela (p. ej. TX-880012)."),
    claims: dict = Depends(autenticar_jwt),
    caso: ConsultarEstadoTransaccionUseCase = Depends(obtener_caso_estado_transaccion),
) -> EstadoTransaccionResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_transaccion, int(claims["sub"]))
    except IdentificadorTransaccionInvalidoError as error:
        return api_error_response(status.HTTP_400_BAD_REQUEST, str(error), traducir=False)
    except TransaccionDelClienteNoEncontradaError as error:
        return api_error_response(status.HTTP_404_NOT_FOUND, str(error), traducir=False)
    except PersistenciaEstadoTransaccionError as error:
        return api_error_response(status.HTTP_503_SERVICE_UNAVAILABLE, str(error), traducir=False)

    return EstadoTransaccionResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=EstadoTransaccionDataSchema(**asdict(respuesta.data)),
    )
