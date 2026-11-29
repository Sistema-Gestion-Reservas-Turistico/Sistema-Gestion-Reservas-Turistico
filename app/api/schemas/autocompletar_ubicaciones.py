from typing import Literal

from pydantic import BaseModel

from app.api.responses import ApiErrorResponse, ApiResponse


class SugerenciaUbicacionItemSchema(BaseModel):
    id: int
    nombre: str
    tipo: Literal["DEPARTAMENTO", "MUNICIPIO"]
    departamento: str | None = None


class AutocompletarUbicacionesDataSchema(BaseModel):
    consulta: str
    total: int
    sugerencias: list[SugerenciaUbicacionItemSchema]


class AutocompletarUbicacionesResponseSchema(ApiResponse[AutocompletarUbicacionesDataSchema]):
    pass


class ErrorAutocompletarResponseSchema(ApiErrorResponse):
    pass
