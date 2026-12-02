"""Errores de la ficha del alojamiento (HU-33).

El id inválido (400) reutiliza ``IdentificadorAlojamientoInvalidoError`` y el
alojamiento inexistente o inactivo (404), ``AlojamientoActivoNoEncontradoError``.
"""


class PersistenciaFichaAlojamientoError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible consultar la ficha del alojamiento")
