from pydantic import BaseModel, ConfigDict, Field

from app.api.responses import ApiErrorResponse, ApiResponse


class ActualizarEstadoHabitacionRequest(BaseModel):
    """Cuerpo de PATCH /api/v1/alojamiento/habitaciones/{id_habitacion}/estado."""

    model_config = ConfigDict(json_schema_extra={"example": {"estado_limpieza": "EN_LIMPIEZA"}})

    estado_limpieza: str | None = Field(
        default=None, description="Obligatorio: LIMPIA, EN_LIMPIEZA o FUERA_DE_SERVICIO."
    )


class EstadoHabitacionDataSchema(BaseModel):
    id_habitacion: int
    numero: str
    estado_limpieza: str
    disponible_para_huespedes: bool = Field(description="True solo si está LIMPIA y sin huéspedes.")
    fecha_actualizacion: str = Field(description="ISO 8601, hora de Colombia.")


class EstadoHabitacionResponseSchema(ApiResponse[EstadoHabitacionDataSchema]):
    pass


class ErrorEstadoHabitacionResponseSchema(ApiErrorResponse):
    pass
