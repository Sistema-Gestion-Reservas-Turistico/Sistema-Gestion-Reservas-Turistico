from pydantic import BaseModel, ConfigDict, Field

from app.api.responses import ApiErrorResponse, ApiResponse


class CambiarEstadoVehiculoRequest(BaseModel):
    """Cuerpo de PATCH /api/v1/transporte/vehiculos/{id_vehiculo}/estado.

    ``estado`` es opcional en el esquema para que el caso de uso responda 400
    con "El estado debe ser ACTIVO o INACTIVO" también cuando falta.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {"estado": "INACTIVO", "motivo": "Mantenimiento preventivo"}
        }
    )

    estado: str | None = Field(default=None, description="Obligatorio. ACTIVO o INACTIVO.")
    motivo: str | None = Field(
        default=None, description="Opcional. Máximo 255 caracteres."
    )


class EstadoVehiculoDataSchema(BaseModel):
    id_vehiculo: int
    placa: str
    estado: str
    motivo: str | None = Field(description="Motivo del último cambio; null si no se indicó.")
    fecha_actualizacion: str | None = Field(
        description="ISO 8601 con zona horaria de Colombia; null si nunca se cambió."
    )


class EstadoVehiculoResponseSchema(ApiResponse[EstadoVehiculoDataSchema]):
    pass


class ErrorEstadoVehiculoResponseSchema(ApiErrorResponse):
    pass
