from dataclasses import dataclass


MENSAJE_ESTADO_TRANSACCION = "Consulta del estado de la transacción exitosa"


@dataclass(frozen=True)
class EstadoTransaccionData:
    id_transaccion: str
    id_reserva: int
    estado: str  # PENDIENTE | APROBADA | RECHAZADA
    motivo_rechazo: str | None
    cupo_liberado: bool
    notificacion_enviada: bool
    puede_reintentar: bool


@dataclass(frozen=True)
class EstadoTransaccionResponse:
    mensaje: str
    data: EstadoTransaccionData
    success: bool = True
