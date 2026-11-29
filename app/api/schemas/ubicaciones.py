from pydantic import BaseModel

from app.api.responses import ApiErrorResponse, ApiResponse


class UbicacionItemSchema(BaseModel):
    id: int
    nombre: str


class ConsultaUbicacionesDataSchema(BaseModel):
    nivel: str
    id_padre: int | None
    total: int
    ubicaciones: list[UbicacionItemSchema]


class ConsultaUbicacionesResponseSchema(ApiResponse[ConsultaUbicacionesDataSchema]):
    pass


class ErrorUbicacionesResponseSchema(ApiErrorResponse):
    pass
