"""Errores del catálogo de servicios del hotel (HU-34).

El id inválido (400) reutiliza ``IdentificadorAlojamientoInvalidoError`` y el
alojamiento inexistente o inactivo (404), ``AlojamientoActivoNoEncontradoError``.
"""


class PersistenciaServiciosAlojamientoError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible consultar los servicios del alojamiento")
