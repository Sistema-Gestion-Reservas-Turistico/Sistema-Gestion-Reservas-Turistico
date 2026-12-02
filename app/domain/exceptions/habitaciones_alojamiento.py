"""Errores de la consulta de tipos de habitación (HU-35).

El id inválido (400) reutiliza ``IdentificadorAlojamientoInvalidoError`` y el
alojamiento inexistente o inactivo (404), ``AlojamientoActivoNoEncontradoError``.
"""


class PersonasInvalidasError(Exception):
    def __init__(self) -> None:
        super().__init__("El número de personas debe ser un entero mayor a 0")


class PersistenciaHabitacionesError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible consultar los tipos de habitación")
