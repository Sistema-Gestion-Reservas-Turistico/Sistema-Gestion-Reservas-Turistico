from pydantic import BaseModel

from app.api.responses import ApiErrorResponse, ApiResponse


class DesgloseCostosSchema(BaseModel):
    costo_transporte: float
    costo_alojamiento: float
    costo_alimentacion: float


class PublicacionPaqueteDataSchema(BaseModel):
    id_paquete: int
    estado: str
    desglose: DesgloseCostosSchema
    subtotal: float
    impuestos: float
    total: float


class PublicacionPaqueteResponseSchema(ApiResponse[PublicacionPaqueteDataSchema]):
    pass


class ComponentesFaltantesDataSchema(BaseModel):
    id_paquete: int
    estado: str
    componentes_faltantes: list[str]


class ErrorPublicacionPaqueteResponseSchema(ApiErrorResponse):
    pass
