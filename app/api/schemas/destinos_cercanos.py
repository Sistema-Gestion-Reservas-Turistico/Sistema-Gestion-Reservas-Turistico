from pydantic import BaseModel, Field

from app.api.responses import ApiErrorResponse, ApiResponse


class ReferenciaSchema(BaseModel):
    latitud: float
    longitud: float


class DestinoCercanoItemSchema(BaseModel):
    id_destino: int
    nombre: str
    municipio: str
    distancia_km: float = Field(description="Distancia en línea recta, redondeada a 0.1 km.")


class DestinosCercanosDataSchema(BaseModel):
    referencia: ReferenciaSchema
    radio_km: float
    total: int = Field(description="Cantidad de destinos devueltos.")
    destinos: list[DestinoCercanoItemSchema]


class DestinosCercanosResponseSchema(ApiResponse[DestinosCercanosDataSchema]):
    pass


class ErrorDestinosCercanosResponseSchema(ApiErrorResponse):
    pass
