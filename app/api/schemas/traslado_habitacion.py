from pydantic import BaseModel, ConfigDict, Field, StrictInt

from app.api.responses import ApiErrorResponse, ApiResponse


class TrasladarHuespedRequest(BaseModel):
    """Cuerpo de PUT /api/v1/alojamiento/huespedes/{id_huesped}/habitacion.

    Los campos son opcionales en el esquema para que el caso de uso responda
    400 "Debe indicar la habitación de destino" si falta.
    """

    model_config = ConfigDict(
        json_schema_extra={"example": {"id_habitacion_destino": 204, "motivo": "Ruido en la habitación"}}
    )

    id_habitacion_destino: StrictInt | None = Field(default=None, description="Obligatorio.")
    motivo: str | None = Field(default=None, description="Opcional. Máximo 200 caracteres.")


class TrasladoHabitacionDataSchema(BaseModel):
    id_huesped: int
    habitacion_anterior: str
    habitacion_nueva: str
    tipo_habitacion: str
    motivo: str
    fecha_traslado: str = Field(description="ISO 8601 con la zona horaria de Colombia.")


class TrasladoHabitacionResponseSchema(ApiResponse[TrasladoHabitacionDataSchema]):
    pass


class ErrorTrasladoHabitacionResponseSchema(ApiErrorResponse):
    pass
