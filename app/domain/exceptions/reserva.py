"""Errores de las reservas y de la selección del método de pago (HU-57)."""


class DatosMetodoPagoInvalidosError(Exception):
    """Identificador de reserva inválido o método de pago faltante (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class MetodoPagoNoDisponibleError(Exception):
    def __init__(self) -> None:
        super().__init__("El método de pago seleccionado no está disponible")


class ReservaNoEncontradaError(Exception):
    """La reserva no existe o es de otro cliente (404)."""

    def __init__(self) -> None:
        super().__init__("No existe una reserva con el identificador indicado")


class ReservaNoEditableError(Exception):
    def __init__(self) -> None:
        super().__init__("La reserva ya no admite cambios en el método de pago")


class PersistenciaMetodoPagoError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible registrar el método de pago")
