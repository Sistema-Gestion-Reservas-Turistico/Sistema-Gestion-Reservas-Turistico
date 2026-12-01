from pydantic import BaseModel, Field

from app.api.responses import ApiErrorResponse, ApiResponse


class DistintivoItemSchema(BaseModel):
    codigo: str = Field(description="Código de la categoría TIPO_TURISMO.")
    nombre: str
    icono: str = Field(description='Ícono configurado para el código; "etiqueta" si no tiene.')


class DistintivosPaqueteDataSchema(BaseModel):
    id_paquete: int
    total: int
    distintivos: list[DistintivoItemSchema]


class DistintivosPaqueteResponseSchema(ApiResponse[DistintivosPaqueteDataSchema]):
    pass


class ErrorDistintivosPaqueteResponseSchema(ApiErrorResponse):
    pass
