from pydantic import BaseModel, Field

from app.api.responses import ApiErrorResponse, ApiResponse


class HabitacionTourSchema(BaseModel):
    numero: str
    tipo_habitacion: str
    estado_ocupacion: str = Field(description="LIBRE u OCUPADA.")
    estado_limpieza: str = Field(description="LIMPIA, EN_LIMPIEZA o FUERA_DE_SERVICIO (HU-39).")
    huespedes: list[str] = Field(description="Nombres de quienes ocupan la habitación.")


class HabitacionesTourDataSchema(BaseModel):
    id_tour: int
    id_alojamiento: int
    total: int
    habitaciones: list[HabitacionTourSchema]


class HabitacionesTourResponseSchema(ApiResponse[HabitacionesTourDataSchema]):
    pass


class ErrorHabitacionesTourResponseSchema(ApiErrorResponse):
    pass
