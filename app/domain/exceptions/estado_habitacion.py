"""Errores del control del estado de limpieza de las habitaciones (HU-39)."""


class DatosEstadoHabitacionInvalidosError(Exception):
    """Identificador o estado de limpieza inválidos (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class HabitacionNoEncontradaError(Exception):
    def __init__(self) -> None:
        super().__init__("No existe una habitación con el identificador indicado")


class HabitacionOcupadaFueraDeServicioError(Exception):
    def __init__(self) -> None:
        super().__init__("Una habitación ocupada no puede pasar a FUERA_DE_SERVICIO")


class PersistenciaEstadoHabitacionError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible actualizar el estado de la habitación")
