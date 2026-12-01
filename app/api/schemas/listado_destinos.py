from pydantic import BaseModel, Field

from app.api.responses import ApiErrorResponse, ApiResponse


class DestinoListadoItemSchema(BaseModel):
    id_destino: int
    nombre: str
    municipio: str
    departamento: str
    tipos_turismo: list[str]


class ListadoDestinosDataSchema(BaseModel):
    tipo_turismo: str | None = Field(
        description="Código del filtro aplicado; null si no se filtró."
    )
    total: int = Field(description="Cantidad de destinos devueltos.")
    destinos: list[DestinoListadoItemSchema]


class ListadoDestinosResponseSchema(ApiResponse[ListadoDestinosDataSchema]):
    pass


class ErrorListadoDestinosResponseSchema(ApiErrorResponse):
    pass
