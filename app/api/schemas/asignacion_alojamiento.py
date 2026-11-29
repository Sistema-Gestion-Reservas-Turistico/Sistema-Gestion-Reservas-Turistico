from pydantic import BaseModel, ConfigDict, Field, StrictInt

from app.api.responses import ApiErrorResponse, ApiResponse


class AsignarAlojamientoRequest(BaseModel):
    """Cuerpo de POST /api/v1/paquetes/admin/{id_paquete}/alojamiento.

    Los campos son opcionales en el esquema para que el caso de uso valide
    cada uno y responda 400 con un mensaje que indique cuál falló.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id_alojamiento": 27,
                "tipo_habitacion": "DOBLE",
                "cantidad_habitaciones": 15,
                "fecha_ingreso": "2027-02-05",
                "fecha_salida": "2027-02-08",
            }
        }
    )

    id_alojamiento: StrictInt | None = Field(
        default=None, description="Alojamiento activo registrado en NEW-02."
    )
    tipo_habitacion: str | None = Field(
        default=None, description="Código activo de la categoría TIPO_HABITACION."
    )
    cantidad_habitaciones: StrictInt | None = Field(
        default=None, description="Habitaciones a reservar; mayor a 0."
    )
    fecha_ingreso: str | None = Field(
        default=None, description="YYYY-MM-DD, dentro de las fechas del paquete."
    )
    fecha_salida: str | None = Field(
        default=None,
        description="YYYY-MM-DD, posterior al ingreso y dentro de las fechas del paquete.",
    )


class AsignacionAlojamientoDataSchema(BaseModel):
    id_paquete: int
    id_alojamiento: int
    nombre_alojamiento: str
    tipo_habitacion: str
    cantidad_habitaciones: int
    fecha_ingreso: str
    fecha_salida: str
    noches: int
    estado_asignacion: str


class AsignacionAlojamientoResponseSchema(ApiResponse[AsignacionAlojamientoDataSchema]):
    pass


class ErrorAsignacionAlojamientoResponseSchema(ApiErrorResponse):
    pass
