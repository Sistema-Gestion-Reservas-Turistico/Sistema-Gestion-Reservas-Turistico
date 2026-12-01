from pydantic import BaseModel, Field

from app.api.responses import ApiErrorResponse, ApiResponse
from app.api.schemas.ficha_destino import CoordenadasDestinoItemSchema


class MapaDestinoDataSchema(BaseModel):
    id_destino: int
    nombre: str
    coordenadas: CoordenadasDestinoItemSchema | None = Field(
        description="Registradas en HU-12; null si el destino aún no las tiene."
    )
    url_mapa: str | None = Field(
        description="Mapa interactivo de Google Maps; null sin coordenadas."
    )


class MapaDestinoResponseSchema(ApiResponse[MapaDestinoDataSchema]):
    pass


class ErrorMapaDestinoResponseSchema(ApiErrorResponse):
    pass
