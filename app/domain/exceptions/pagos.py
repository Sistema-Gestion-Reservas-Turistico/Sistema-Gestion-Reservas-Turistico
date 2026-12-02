"""Errores del procesamiento y la confirmación de pagos (HU-58).

La reserva inexistente o ajena reutiliza ``ReservaNoEncontradaError`` (HU-57).
"""


class DatosPagoInvalidosError(Exception):
    """Reserva o token de pago faltantes o inválidos (400)."""

    def __init__(self, mensaje: str = "Debe indicar la reserva y el token de pago") -> None:
        super().__init__(mensaje)


class PagoYaAprobadoError(Exception):
    def __init__(self) -> None:
        super().__init__("La reserva ya tiene un pago aprobado")


class PagoEnProcesoError(Exception):
    def __init__(self) -> None:
        super().__init__("La reserva tiene un pago pendiente de confirmación en la pasarela")


class ReservaNoPagableError(Exception):
    """Cancelada, con la retención vencida (NEW-05) o sin método de pago (HU-57) (409)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class PrecioNoDisponibleError(Exception):
    """API_INT_CosteoTotal no puede costear el paquete (faltan componentes o tarifas) (409)."""

    def __init__(self) -> None:
        super().__init__("El paquete de la reserva no tiene costos definidos")


class PasarelaNoDisponibleError(Exception):
    def __init__(self) -> None:
        super().__init__("La pasarela de pagos no está disponible. Intente de nuevo más tarde")


class PersistenciaPagoError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible procesar el pago")


# ── Webhook ─────────────────────────────────────────────────────────────


class EventoPagoInvalidoError(Exception):
    """Cuerpo del evento mal formado o con datos que no cuadran (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class FirmaEventoInvalidaError(Exception):
    def __init__(self) -> None:
        super().__init__("La firma del evento de la pasarela no es válida")


class TransaccionNoEncontradaError(Exception):
    def __init__(self) -> None:
        super().__init__("No existe una transacción con el identificador indicado")
