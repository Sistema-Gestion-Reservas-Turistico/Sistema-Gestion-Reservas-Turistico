from pydantic import BaseModel, Field

from app.api.responses import ApiErrorResponse, ApiResponse


class PuntoAbordajeDataSchema(BaseModel):
    id_reserva: int
    nombre_punto: str
    latitud: float
    longitud: float
    fecha_abordaje: str = Field(description="YYYY-MM-DD: inicio del transporte del paquete.")
    hora_abordaje: str | None = Field(description="HH:MM: hora_programada de la parada.")
    url_mapa: str = Field(description="Mapa interactivo (API_GoogleMaps, TEC-05).")


class PuntoAbordajeResponseSchema(ApiResponse[PuntoAbordajeDataSchema]):
    pass


class ErrorPuntoAbordajeResponseSchema(ApiErrorResponse):
    pass
