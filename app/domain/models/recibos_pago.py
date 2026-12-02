from dataclasses import dataclass, field


MENSAJE_RECIBOS = "Consulta de recibos exitosa"
MENSAJE_SIN_RECIBOS = "No existen recibos de pago para el cliente"
PAGINA_POR_DEFECTO = 1
TAMANO_POR_DEFECTO = 10


@dataclass(frozen=True)
class ReciboPagoData:
    numero_recibo: str
    id_transaccion: str
    id_reserva: int
    fecha_pago: str | None  # ISO 8601 con zona de Colombia
    monto: int
    metodo_pago: str


@dataclass(frozen=True)
class RecibosPagoData:
    pagina: int
    total: int  # recibos del cliente en todas las páginas
    recibos: list[ReciboPagoData] = field(default_factory=list)


@dataclass(frozen=True)
class RecibosPagoResponse:
    mensaje: str
    data: RecibosPagoData
    success: bool = True
