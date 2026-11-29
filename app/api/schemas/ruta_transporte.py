from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictFloat, StrictInt

from app.api.responses import ApiErrorResponse, ApiResponse


class ParadaRequest(BaseModel):
    orden: StrictInt | None = Field(
        default=None, description="Posición en el recorrido: 1, 2, 3... sin saltos."
    )
    nombre: str | None = Field(default=None, description="Nombre de la parada.")
    tipo_parada: str | None = Field(
        default=None, description="Código activo de la categoría TIPO_PARADA."
    )
    latitud: StrictFloat | None = Field(default=None, description="Entre -90 y 90.")
    longitud: StrictFloat | None = Field(default=None, description="Entre -180 y 180.")
    hora_programada: str | None = Field(
        default=None, description="Opcional. Formato HH:MM (24 horas)."
    )
    es_punto_abordaje: StrictBool | None = Field(
        default=None, description="Si los pasajeros pueden abordar aquí."
    )


class RutaRequest(BaseModel):
    """Cuerpo de POST /api/v1/transporte/rutas y de PUT /{id_ruta}.

    Los campos son opcionales en el esquema para que el caso de uso valide
    cada uno y responda 400 con un mensaje que nombre la regla incumplida.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "nombre": "Armenia - Salento",
                "id_destino": 15,
                "paradas": [
                    {
                        "orden": 1,
                        "nombre": "Terminal de Armenia",
                        "tipo_parada": "ORIGEN",
                        "latitud": 4.5339,
                        "longitud": -75.6811,
                        "hora_programada": "07:00",
                        "es_punto_abordaje": True,
                    },
                    {
                        "orden": 2,
                        "nombre": "Mirador de Boquía",
                        "tipo_parada": "ATRACTIVO",
                        "latitud": 4.6105,
                        "longitud": -75.6156,
                        "hora_programada": "07:35",
                        "es_punto_abordaje": False,
                    },
                    {
                        "orden": 3,
                        "nombre": "Reserva Natural Demo",
                        "tipo_parada": "DESTINO",
                        "latitud": 4.6372,
                        "longitud": -75.5712,
                        "hora_programada": "08:00",
                        "es_punto_abordaje": False,
                    },
                ],
            }
        }
    )

    nombre: str | None = Field(default=None, description="Obligatorio. Único por destino.")
    id_destino: StrictInt | None = Field(
        default=None, description="Obligatorio. Destino existente y activo (HU-16)."
    )
    paradas: list[ParadaRequest] | None = Field(
        default=None,
        description="Obligatorio. Al menos dos, con al menos un punto de abordaje.",
    )


class RutaDataSchema(BaseModel):
    id_ruta: int
    nombre: str
    id_destino: int
    total_paradas: int
    puntos_abordaje: int
    estado: str


class RutaResponseSchema(ApiResponse[RutaDataSchema]):
    pass


class ErrorRutaResponseSchema(ApiErrorResponse):
    pass
