from pydantic import BaseModel, Field

from app.api.responses import ApiErrorResponse, ApiResponse


class HabitacionCatalogoItemSchema(BaseModel):
    tipo_habitacion: str = Field(description="Código de la categoría TIPO_HABITACION.")
    nombre: str
    capacidad_personas: int
    disponibles: int = Field(description="Habitaciones libres esta noche (API_INT_DispoHotel).")
    precio_noche: int | float


class HabitacionesAlojamientoDataSchema(BaseModel):
    id_alojamiento: int
    personas: int | None = Field(description="Tamaño del grupo; null si no se filtró.")
    total: int
    habitaciones: list[HabitacionCatalogoItemSchema]


class HabitacionesAlojamientoResponseSchema(ApiResponse[HabitacionesAlojamientoDataSchema]):
    pass


class ErrorHabitacionesAlojamientoResponseSchema(ApiErrorResponse):
    pass
