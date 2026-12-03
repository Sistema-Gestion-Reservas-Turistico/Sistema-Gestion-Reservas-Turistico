from pydantic import BaseModel, Field

from app.api.responses import ApiErrorResponse, ApiResponse


class CoordenadasAlojamientoSchema(BaseModel):
    latitud: float
    longitud: float


class MapaAlojamientoDataSchema(BaseModel):
    id_alojamiento: int
    nombre: str
    coordenadas: CoordenadasAlojamientoSchema | None = Field(
        description="Coordenadas registradas en NEW-02; null si no tiene."
    )
    url_mapa: str | None = Field(description="Mapa interactivo de API_GoogleMaps; null si no hay coordenadas.")


class MapaAlojamientoResponseSchema(ApiResponse[MapaAlojamientoDataSchema]):
    pass


class ErrorMapaAlojamientoResponseSchema(ApiErrorResponse):
    pass
