from pydantic import BaseModel, Field

from app.api.responses import ApiErrorResponse, ApiResponse


class ParadaItemSchema(BaseModel):
    orden: int = Field(description="Posición de la parada en el recorrido (NEW-03).")
    nombre: str
    tipo_parada: str = Field(description="Tipo definido en NEW-03 (ORIGEN, ATRACTIVO, DESTINO...).")
    hora_programada: str | None = Field(description="HH:MM; null si la parada no tiene hora.")


class ParadasRutaDataSchema(BaseModel):
    id_ruta: int
    total: int
    paradas: list[ParadaItemSchema]


class ParadasRutaResponseSchema(ApiResponse[ParadasRutaDataSchema]):
    pass


class ErrorParadasRutaResponseSchema(ApiErrorResponse):
    pass
