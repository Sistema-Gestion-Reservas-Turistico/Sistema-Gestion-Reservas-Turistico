"""Errores de la consulta del progreso del trayecto (HU-30).

El id de ruta inválido reutiliza ``IdentificadorRutaInvalidoError`` de HU-26.
"""


class FechaProgresoInvalidaError(Exception):
    def __init__(self, mensaje: str = "La fecha debe tener el formato YYYY-MM-DD") -> None:
        super().__init__(mensaje)


class ViajeNoProgramadoError(Exception):
    """La ruta no existe o no tiene viaje en la fecha (404)."""

    def __init__(self) -> None:
        super().__init__("No existe un viaje programado para la ruta y la fecha indicadas")


class PersistenciaProgresoError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible consultar el progreso del trayecto")
