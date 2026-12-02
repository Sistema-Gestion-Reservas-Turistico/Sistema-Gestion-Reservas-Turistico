from dataclasses import dataclass


MENSAJE_DOCUMENTO_REGISTRADO = "Documento del vehículo registrado exitosamente"


@dataclass(frozen=True)
class RegistrarDocumentoCreate:
    """Datos tal como llegan; el caso de uso los valida."""

    tipo_documento: str | None = None
    numero_documento: str | None = None
    fecha_expedicion: str | None = None
    fecha_vencimiento: str | None = None
    archivo_url: str | None = None


@dataclass(frozen=True)
class DocumentoVehiculoData:
    id_documento: int
    id_vehiculo: int
    tipo_documento: str
    numero_documento: str
    fecha_vencimiento: str  # YYYY-MM-DD
    estado_documento: str
    dias_para_vencer: int


@dataclass(frozen=True)
class DocumentoVehiculoResponse:
    mensaje: str
    data: DocumentoVehiculoData
    success: bool = True
