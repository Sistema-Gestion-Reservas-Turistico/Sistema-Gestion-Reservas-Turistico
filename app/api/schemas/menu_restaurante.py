from pydantic import BaseModel, Field

from app.api.responses import ApiErrorResponse, ApiResponse


class EtiquetaDietaSchema(BaseModel):
    codigo: str = Field(description="Código de la categoría RESTRICCION_ALIMENTARIA.")
    nombre: str


class ItemCartaSchema(BaseModel):
    id_item: int
    nombre: str
    precio: int | float
    etiquetas_dieta: list[EtiquetaDietaSchema]
    alergenos: list[str]


class CartaRestauranteDataSchema(BaseModel):
    id_restaurante: int
    etiqueta_filtro: str | None = Field(description="Etiqueta filtrada; null si no se filtró.")
    total_items: int
    items: list[ItemCartaSchema]


class CartaRestauranteResponseSchema(ApiResponse[CartaRestauranteDataSchema]):
    pass


class ErrorCartaRestauranteResponseSchema(ApiErrorResponse):
    pass
