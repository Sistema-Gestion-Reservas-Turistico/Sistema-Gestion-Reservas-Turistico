from pydantic import BaseModel, ConfigDict, Field

from app.api.responses import ApiErrorResponse, ApiResponse


class RegistrarDocumentoRequest(BaseModel):
    """Cuerpo de POST /api/v1/transporte/vehiculos/{id_vehiculo}/documentos.

    Los campos son opcionales en el esquema para que el caso de uso responda
    400 con un mensaje que diga cuál falló.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "tipo_documento": "SOAT",
                "numero_documento": "SOAT-2026-4471",
                "fecha_expedicion": "2026-03-16",
                "fecha_vencimiento": "2027-03-15",
                "archivo_url": "https://almacenamiento.ejemplo.com/vehiculos/1/soat.pdf",
            }
        }
    )

    tipo_documento: str | None = Field(default=None, description="SOAT, REVISION_TECNICOMECANICA o SEGURO.")
    numero_documento: str | None = Field(default=None, description="Obligatorio.")
    fecha_expedicion: str | None = Field(default=None, description="Opcional. YYYY-MM-DD.")
    fecha_vencimiento: str | None = Field(
        default=None, description="Obligatoria. YYYY-MM-DD; no anterior a hoy ni a la expedición."
    )
    archivo_url: str | None = Field(default=None, description="Soporte ya almacenado (TEC-09).")


class DocumentoVehiculoDataSchema(BaseModel):
    id_documento: int
    id_vehiculo: int
    tipo_documento: str
    numero_documento: str
    fecha_vencimiento: str
    estado_documento: str = Field(description="VIGENTE, POR_VENCER (30 días o menos) o VENCIDO.")
    dias_para_vencer: int


class DocumentoVehiculoResponseSchema(ApiResponse[DocumentoVehiculoDataSchema]):
    pass


class ErrorDocumentoVehiculoResponseSchema(ApiErrorResponse):
    pass
