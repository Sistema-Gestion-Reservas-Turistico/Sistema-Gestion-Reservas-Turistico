from pydantic import BaseModel, Field

from app.api.responses import ApiErrorResponse, ApiResponse


class DesgloseCobroSchema(BaseModel):
    costo_transporte: int
    costo_alojamiento: int
    costo_alimentacion: int


class ResumenCobroDataSchema(BaseModel):
    id_reserva: int
    id_paquete: int
    nombre_paquete: str
    estado_reserva: str
    desglose: DesgloseCobroSchema
    subtotal: int = Field(description="Suma de los costos del desglose.")
    impuestos: int
    total: int = Field(description="subtotal + impuestos; es el monto que cobra HU-58.")
    moneda: str


class ResumenCobroResponseSchema(ApiResponse[ResumenCobroDataSchema]):
    pass


class ErrorResumenCobroResponseSchema(ApiErrorResponse):
    pass
