from pydantic import BaseModel, Field

from app.api.responses import ApiErrorResponse, ApiResponse


class RestriccionesCategoriaDataSchema(BaseModel):
    categoria: str
    edad_minima: int | None = Field(description="null si la categoría no tiene rango definido.")
    edad_maxima_sugerida: int | None = Field(
        description="null si la categoría no tiene rango definido."
    )
    restricciones: list[str]


class RestriccionesCategoriaResponseSchema(ApiResponse[RestriccionesCategoriaDataSchema]):
    pass


class ErrorRestriccionesCategoriaResponseSchema(ApiErrorResponse):
    pass
