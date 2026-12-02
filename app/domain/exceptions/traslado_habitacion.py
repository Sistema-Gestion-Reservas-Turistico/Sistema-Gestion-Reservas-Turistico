"""Errores del traslado de habitación de un huésped (HU-38).

El huésped inexistente o de otro guía reutiliza
``HuespedDelGuiaNoEncontradoError`` de HU-37.
"""


class DatosTrasladoInvalidosError(Exception):
    """Habitación de destino o motivo inválidos (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class HabitacionDestinoNoEncontradaError(Exception):
    def __init__(self) -> None:
        super().__init__("No existe la habitación de destino indicada")


class HabitacionNoDisponibleError(Exception):
    """Ocupada, sin limpiar, sin capacidad o de otro alojamiento (409)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class HuespedSinHabitacionError(Exception):
    def __init__(self) -> None:
        super().__init__("El huésped no tiene una habitación asignada")


class PersistenciaTrasladoError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible trasladar al huésped")
