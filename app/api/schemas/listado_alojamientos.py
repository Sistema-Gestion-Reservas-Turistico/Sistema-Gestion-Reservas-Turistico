from pydantic import BaseModel, Field

from app.api.responses import ApiErrorResponse, ApiResponse


class AlojamientoTarjetaSchema(BaseModel):
    id_alojamiento: int
    nombre: str
    municipio: str
    precio_desde: int | float = Field(description="Menor precio por noche de sus tipos de habitación.")
    imagen_url: str | None = Field(description="Foto principal; null si no tiene fotos.")


class ListadoAlojamientosDataSchema(BaseModel):
    id_municipio: int | None = Field(description="Municipio filtrado; null si no se filtró.")
    pagina: int
    total: int = Field(description="Alojamientos que cumplen el filtro, sumando todas las páginas.")
    alojamientos: list[AlojamientoTarjetaSchema]


class ListadoAlojamientosResponseSchema(ApiResponse[ListadoAlojamientosDataSchema]):
    pass


class ErrorListadoAlojamientosResponseSchema(ApiErrorResponse):
    pass
