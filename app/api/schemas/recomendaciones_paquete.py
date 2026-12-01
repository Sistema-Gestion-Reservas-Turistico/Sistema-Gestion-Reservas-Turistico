from typing import Literal

from pydantic import BaseModel

from app.api.responses import ApiErrorResponse, ApiResponse


class RecomendacionItemSchema(BaseModel):
    tipo: Literal["ROPA", "CALZADO", "EQUIPO"]
    descripcion: str


class RecomendacionesPaqueteDataSchema(BaseModel):
    id_paquete: int
    total: int
    recomendaciones: list[RecomendacionItemSchema]


class RecomendacionesPaqueteResponseSchema(ApiResponse[RecomendacionesPaqueteDataSchema]):
    pass


class ErrorRecomendacionesPaqueteResponseSchema(ApiErrorResponse):
    pass
