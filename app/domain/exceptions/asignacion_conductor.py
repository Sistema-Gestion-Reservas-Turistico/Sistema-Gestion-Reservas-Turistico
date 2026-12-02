"""Errores de la asignación de conductor al vehículo (HU-22).

El vehículo inexistente (404) reutiliza ``VehiculoNoEncontradoError``.
"""


class DatosAsignacionConductorInvalidosError(Exception):
    """Identificador, conductor o fechas inválidos (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class ConductorNoEncontradoError(Exception):
    """El usuario no existe, no está activo o no tiene rol Conductor (404)."""

    def __init__(self) -> None:
        super().__init__("No existe un conductor activo con el identificador indicado")


class ConflictoAsignacionConductorError(Exception):
    """Base de las reglas que responden 409; el mensaje dice cuál falló."""


class VehiculoNoActivoError(ConflictoAsignacionConductorError):
    def __init__(self) -> None:
        super().__init__("El vehículo no está ACTIVO")


class ConductorNoDisponibleError(ConflictoAsignacionConductorError):
    def __init__(self) -> None:
        super().__init__(
            "Error de disponibilidad: el conductor ya tiene una asignación en esa fecha y hora"
        )


class VehiculoConOtroConductorError(ConflictoAsignacionConductorError):
    """Otro conductor ya tiene el vehículo en parte del rango (no es el mismo rango)."""

    def __init__(self) -> None:
        super().__init__(
            "El vehículo ya tiene otro conductor asignado en parte de ese rango de fechas"
        )


class PersistenciaAsignacionConductorError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible asignar el conductor al vehículo")
