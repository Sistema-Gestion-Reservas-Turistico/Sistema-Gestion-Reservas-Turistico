from pydantic import BaseModel, ConfigDict, Field, StrictInt

from app.api.responses import ApiErrorResponse, ApiResponse


class PasajeroRequest(BaseModel):
    documento: str | None = Field(default=None, description="Letras, números o guiones; máximo 20.")
    nombre: str | None = Field(default=None, description="Máximo 100 caracteres.")
    fecha_nacimiento: str | None = Field(default=None, description="YYYY-MM-DD.")


class CrearReservaRequest(BaseModel):
    """Cuerpo de POST /api/v1/reservas.

    Los campos son opcionales en el esquema para que el caso de uso responda
    400 con un mensaje que diga cuál falló.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id_paquete": 301,
                "num_viajeros": 2,
                "pasajeros": [
                    {"documento": "1094123456", "nombre": "Laura Gómez", "fecha_nacimiento": "1990-05-14"},
                    {"documento": "1094654321", "nombre": "Andrés Gómez", "fecha_nacimiento": "1988-11-02"},
                ],
            }
        }
    )

    id_paquete: StrictInt | None = Field(default=None, description="Paquete PUBLICADO.")
    num_viajeros: StrictInt | None = Field(default=None, description="Entero mayor a 0.")
    pasajeros: list[PasajeroRequest] | None = Field(
        default=None, description="Uno por viajero: tantos como num_viajeros."
    )


class ReservaCreadaDataSchema(BaseModel):
    id_reserva: int
    id_paquete: int
    nombre_paquete: str
    num_viajeros: int
    fecha_inicio: str
    fecha_fin: str
    estado: str
    cupo_retenido_hasta: str = Field(description="ISO 8601; si no se paga antes, el cupo se libera.")


class ReservaCreadaResponseSchema(ApiResponse[ReservaCreadaDataSchema]):
    pass


class ErrorReservaResponseSchema(ApiErrorResponse):
    pass
