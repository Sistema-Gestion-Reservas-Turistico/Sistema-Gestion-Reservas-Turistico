from pydantic import BaseModel, ConfigDict, Field, StrictInt

from app.api.responses import ApiErrorResponse, ApiResponse


class ProcesarPagoRequest(BaseModel):
    """Cuerpo de POST /api/v1/pagos/procesar. El monto no se recibe: lo calcula el backend."""

    model_config = ConfigDict(json_schema_extra={"example": {"id_reserva": 9001, "token_pago": "tok_demo_123"}})

    id_reserva: StrictInt | None = Field(default=None, description="Obligatorio. Reserva PENDIENTE_PAGO del cliente.")
    token_pago: str | None = Field(default=None, description="Obligatorio. Token generado por la pasarela.")


class TransaccionPagoDataSchema(BaseModel):
    id_transaccion: str
    id_reserva: int
    monto: int = Field(description="Calculado con API_INT_CosteoTotal.")
    moneda: str
    metodo_pago: str
    estado: str = Field(description="PENDIENTE, APROBADA o RECHAZADA.")
    referencia: str


class TransaccionPagoResponseSchema(ApiResponse[TransaccionPagoDataSchema]):
    pass


class ResultadoWebhookDataSchema(BaseModel):
    id_transaccion: str
    estado_transaccion: str
    estado_reserva: str
    codigo_qr: str | None = Field(default=None, description="QR emitido cuando el pago se aprueba.")


class ResultadoWebhookResponseSchema(ApiResponse[ResultadoWebhookDataSchema]):
    pass


class ErrorPagoResponseSchema(ApiErrorResponse):
    pass


# ── HU-60: recibos de pago ──────────────────────────────────────────────


class ReciboPagoSchema(BaseModel):
    numero_recibo: str = Field(description="REC-<año>-<consecutivo>; se asigna al aprobarse el pago.")
    id_transaccion: str
    id_reserva: int
    fecha_pago: str | None = Field(description="ISO 8601, hora de Colombia: cuándo se aprobó el pago.")
    monto: int
    metodo_pago: str


class RecibosPagoDataSchema(BaseModel):
    pagina: int
    total: int = Field(description="Recibos del cliente en todas las páginas.")
    recibos: list[ReciboPagoSchema]


class RecibosPagoResponseSchema(ApiResponse[RecibosPagoDataSchema]):
    pass


# ── HU-56: estado y alerta de la transacción ────────────────────────────


class EstadoTransaccionDataSchema(BaseModel):
    id_transaccion: str
    id_reserva: int
    estado: str = Field(description="PENDIENTE, APROBADA o RECHAZADA.")
    motivo_rechazo: str | None = Field(description="Motivo informado por la pasarela; null si no fue rechazada.")
    cupo_liberado: bool = Field(description="True si el rechazo liberó el cupo retenido (NEW-05).")
    notificacion_enviada: bool = Field(description="True si se avisó al cliente por correo o SMS.")
    puede_reintentar: bool = Field(description="True si fue rechazada y la reserva sigue PENDIENTE_PAGO.")


class EstadoTransaccionResponseSchema(ApiResponse[EstadoTransaccionDataSchema]):
    pass
