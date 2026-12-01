from pydantic import BaseModel, Field

from app.api.responses import ApiErrorResponse, ApiResponse


class ServicioAlojamientoItemSchema(BaseModel):
    codigo: str = Field(description="Código de la categoría SERVICIO_ALOJAMIENTO.")
    nombre: str
    icono: str = Field(description='Ícono configurado para el código; "check" si no tiene.')


class ServiciosAlojamientoDataSchema(BaseModel):
    id_alojamiento: int
    total: int
    servicios: list[ServicioAlojamientoItemSchema]


class ServiciosAlojamientoResponseSchema(ApiResponse[ServiciosAlojamientoDataSchema]):
    pass


class ErrorServiciosAlojamientoResponseSchema(ApiErrorResponse):
    pass
