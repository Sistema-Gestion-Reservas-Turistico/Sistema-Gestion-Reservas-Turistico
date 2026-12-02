"""Errores de las reservas: creación (NEW-05) y método de pago (HU-57)."""


class DatosMetodoPagoInvalidosError(Exception):
    """Identificador de reserva inválido o método de pago faltante (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class MetodoPagoNoDisponibleError(Exception):
    def __init__(self) -> None:
        super().__init__("El método de pago seleccionado no está disponible")


class ReservaNoEncontradaError(Exception):
    """La reserva no existe o es de otro cliente (404)."""

    def __init__(self, mensaje: str = "No existe una reserva con el identificador indicado") -> None:
        super().__init__(mensaje)


class ReservaNoEditableError(Exception):
    def __init__(self) -> None:
        super().__init__("La reserva ya no admite cambios en el método de pago")


class PersistenciaMetodoPagoError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible registrar el método de pago")


# ── NEW-05: creación de la reserva ──────────────────────────────────────


class DatosReservaInvalidosError(Exception):
    """Paquete, viajeros o pasajeros inválidos o incompletos (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class PaquetePublicadoNoEncontradoError(Exception):
    def __init__(self) -> None:
        super().__init__("No existe un paquete publicado con el identificador indicado")


class CuposInsuficientesError(Exception):
    def __init__(self) -> None:
        super().__init__("El paquete no tiene cupos suficientes para el número de viajeros")


class PaqueteIniciadoError(Exception):
    def __init__(self) -> None:
        super().__init__("El paquete ya inició y no admite nuevas reservas")


class PersistenciaReservaError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible crear la reserva")
