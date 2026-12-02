from pydantic import BaseModel, Field

from app.api.responses import ApiErrorResponse, ApiResponse


class FichaAlojamientoDataSchema(BaseModel):
    id_alojamiento: int
    nombre: str
    descripcion: str
    direccion: str
    municipio: str
    departamento: str
    servicios: list[str] = Field(description="Códigos de SERVICIO_ALOJAMIENTO; el detalle con íconos está en HU-34.")
    imagenes: list[str] = Field(description="URLs registradas en NEW-02.")
    total_habitaciones: int = Field(description="Suma de habitaciones de todos los tipos (detalle en HU-35).")


class FichaAlojamientoResponseSchema(ApiResponse[FichaAlojamientoDataSchema]):
    pass


class ErrorFichaAlojamientoResponseSchema(ApiErrorResponse):
    pass
