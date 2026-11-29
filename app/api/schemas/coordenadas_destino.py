from pydantic import BaseModel, Field

from app.api.responses import ApiErrorResponse, ApiResponse


class RegistrarCoordenadasRequest(BaseModel):
    latitud: float = Field(ge=-90, le=90)
    longitud: float = Field(ge=-180, le=180)


class CoordenadasDestinoResponseData(BaseModel):
    id_destino: int
    nombre: str
    id_municipio: int
    latitud: float
    longitud: float
    estado_coordenadas: str


class RegistrarCoordenadasResponse(ApiResponse[CoordenadasDestinoResponseData]):
    pass


class ErrorCoordenadasResponse(ApiErrorResponse):
    pass
