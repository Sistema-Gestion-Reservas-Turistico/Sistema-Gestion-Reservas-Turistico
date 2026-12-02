"""Errores de la consulta de habitaciones del tour (HU-36)."""


class IdentificadorTourInvalidoError(Exception):
    def __init__(self) -> None:
        super().__init__("El identificador del tour no es válido")


class TourDelGuiaNoEncontradoError(Exception):
    def __init__(self) -> None:
        super().__init__("No existe un tour asignado al guía con el identificador indicado")


class PersistenciaHabitacionesTourError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible consultar las habitaciones del tour")
