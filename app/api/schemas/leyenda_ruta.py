from pydantic import BaseModel, Field

from app.api.responses import ApiErrorResponse, ApiResponse


class TipoParadaLeyendaSchema(BaseModel):
    tipo_parada: str = Field(description="Código de la categoría TIPO_PARADA (HU-02).")
    nombre: str
    icono: str = Field(description='Ícono configurado para el tipo; "punto" si no tiene.')


class ParadaLeyendaSchema(BaseModel):
    orden: int
    nombre: str
    tipo_parada: str
    icono: str


class LeyendaRutaDataSchema(BaseModel):
    id_ruta: int
    leyenda: list[TipoParadaLeyendaSchema]
    paradas: list[ParadaLeyendaSchema]


class LeyendaRutaResponseSchema(ApiResponse[LeyendaRutaDataSchema]):
    pass


class ErrorLeyendaRutaResponseSchema(ApiErrorResponse):
    pass
