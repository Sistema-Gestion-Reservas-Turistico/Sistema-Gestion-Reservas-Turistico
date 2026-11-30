"""Errores del cambio de estado operativo del vehículo (HU-23).

El vehículo inexistente (404) reutiliza ``VehiculoNoEncontradoError``.
"""


ESTADO_INVALIDO = "El estado debe ser ACTIVO o INACTIVO"


class DatosEstadoVehiculoInvalidosError(Exception):
    """Identificador, estado o motivo inválidos (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class VehiculoAjenoError(Exception):
    def __init__(self) -> None:
        super().__init__("El vehículo no está asignado al conductor autenticado")


class VehiculoConViajesProgramadosError(Exception):
    def __init__(self) -> None:
        super().__init__(
            "El vehículo tiene viajes programados y no puede inactivarse"
        )


class PersistenciaEstadoVehiculoError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible actualizar el estado del vehículo")
