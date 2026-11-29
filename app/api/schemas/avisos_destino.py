from typing import Literal

from pydantic import BaseModel, Field

from app.api.responses import ApiErrorResponse, ApiResponse


class AvisoDestinoItemSchema(BaseModel):
    id_aviso: int
    tipo: str = Field(description="Tipo de aviso, por ejemplo RESTRICCION o ALERTA.")
    mensaje: str
    vigente_desde: str | None = Field(description="YYYY-MM-DD; null = desde siempre.")
    vigente_hasta: str | None = Field(description="YYYY-MM-DD; null = sin fecha de fin.")


class AvisosDestinoDataSchema(BaseModel):
    id_destino: int
    estado_destino: Literal["ABIERTO", "RESTRINGIDO", "CERRADO"] = Field(
        description="Estado actual del destino; se devuelve aunque no haya avisos."
    )
    total_avisos: int
    avisos: list[AvisoDestinoItemSchema]


class AvisosDestinoResponseSchema(ApiResponse[AvisosDestinoDataSchema]):
    pass


class ErrorAvisosDestinoResponseSchema(ApiErrorResponse):
    pass
