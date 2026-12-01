from dataclasses import dataclass


MENSAJE_METODO_PAGO_SELECCIONADO = "Método de pago seleccionado exitosamente"


@dataclass(frozen=True)
class SeleccionarMetodoPagoCreate:
    """Datos tal como llegan; el caso de uso los valida."""

    metodo_pago: str | None = None


@dataclass(frozen=True)
class MetodoPagoReservaData:
    id_reserva: int
    metodo_pago: str  # código registrado en METODO_PAGO
    nombre: str  # nombre del método en parámetros
    estado_reserva: str


@dataclass(frozen=True)
class MetodoPagoReservaResponse:
    mensaje: str
    data: MetodoPagoReservaData
    success: bool = True
