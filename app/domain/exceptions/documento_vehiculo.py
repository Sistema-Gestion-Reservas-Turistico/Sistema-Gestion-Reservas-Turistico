"""Errores del registro de documentos del vehículo (HU-24)."""


class DatosDocumentoInvalidosError(Exception):
    """Tipo, número, fechas o soporte inválidos (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class VehiculoDelConductorNoEncontradoError(Exception):
    """El vehículo no existe o no es del conductor autenticado (404)."""

    def __init__(self) -> None:
        super().__init__("No existe un vehículo del conductor con el identificador indicado")


class DocumentoVigenteDuplicadoError(Exception):
    def __init__(self) -> None:
        super().__init__("Ya existe un documento vigente de este tipo para el vehículo")


class PersistenciaDocumentoError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible registrar el documento del vehículo")
