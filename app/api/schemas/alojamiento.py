from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt

from app.api.responses import ApiErrorResponse, ApiResponse


class HabitacionRequest(BaseModel):
    tipo_habitacion: str | None = Field(
        default=None, description="Código activo de la categoría TIPO_HABITACION."
    )
    cantidad: StrictInt | None = Field(
        default=None, description="Número de habitaciones de este tipo; mayor a 0."
    )
    capacidad_personas: StrictInt | None = Field(
        default=None, description="Personas por habitación; mayor a 0."
    )
    precio_noche: StrictFloat | None = Field(
        default=None, description="Precio por noche; mayor a 0."
    )


class AlojamientoRequest(BaseModel):
    """Cuerpo de POST /api/v1/alojamiento/admin y de PUT /{id_alojamiento}.

    Los campos son opcionales en el esquema para que el caso de uso valide
    cada uno y responda 400 con un mensaje que nombre la regla incumplida.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "nombre": "Hotel Aliado Central",
                "descripcion": "Hotel en el centro de Armenia, cerca de la plaza de Bolívar.",
                "direccion": "Calle 21 # 15-30",
                "id_municipio": 63001,
                "latitud": 4.5339,
                "longitud": -75.6811,
                "servicios": ["WIFI", "PISCINA", "PARQUEADERO"],
                "habitaciones": [
                    {"tipo_habitacion": "SENCILLA", "cantidad": 10, "capacidad_personas": 1, "precio_noche": 120000},
                    {"tipo_habitacion": "DOBLE", "cantidad": 20, "capacidad_personas": 2, "precio_noche": 180000},
                    {"tipo_habitacion": "TRIPLE", "cantidad": 10, "capacidad_personas": 3, "precio_noche": 240000},
                ],
                "imagenes": ["https://almacenamiento.ejemplo.com/alojamientos/aliado-central/fachada.jpg"],
            }
        }
    )

    nombre: str | None = Field(default=None, description="Obligatorio. Único por municipio.")
    descripcion: str | None = Field(default=None, description="Descripción del alojamiento.")
    direccion: str | None = Field(default=None, description="Obligatoria.")
    id_municipio: StrictInt | None = Field(
        default=None, description="Obligatorio. Municipio existente y habilitado (HU-14)."
    )
    latitud: StrictFloat | None = Field(default=None, description="Entre -90 y 90.")
    longitud: StrictFloat | None = Field(default=None, description="Entre -180 y 180.")
    servicios: list[str] | None = Field(
        default=None, description="Códigos de servicios (WIFI, PISCINA...)."
    )
    habitaciones: list[HabitacionRequest] | None = Field(
        default=None, description="Obligatorio. Al menos un tipo de habitación."
    )
    imagenes: list[str] | None = Field(
        default=None, description="URLs de fotos ya almacenadas (TEC-09)."
    )


class AlojamientoDataSchema(BaseModel):
    id_alojamiento: int
    nombre: str
    id_municipio: int
    total_habitaciones: int
    tipos_habitacion: list[str]
    estado: str


class AlojamientoResponseSchema(ApiResponse[AlojamientoDataSchema]):
    pass


class ErrorAlojamientoResponseSchema(ApiErrorResponse):
    pass
