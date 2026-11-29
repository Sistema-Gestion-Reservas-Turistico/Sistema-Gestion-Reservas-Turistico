from pydantic import BaseModel

from app.api.responses import ApiErrorResponse, ApiResponse


class PuntoMapaRutaSchema(BaseModel):
    orden: int
    nombre: str
    latitud: float
    longitud: float


class MapaRutaDataSchema(BaseModel):
    id_ruta: int
    nombre: str
    distancia_km: float
    duracion_estimada_min: int
    puntos: list[PuntoMapaRutaSchema]
    url_mapa: str


class MapaRutaResponseSchema(ApiResponse[MapaRutaDataSchema]):
    pass


class ErrorMapaRutaResponseSchema(ApiErrorResponse):
    pass
