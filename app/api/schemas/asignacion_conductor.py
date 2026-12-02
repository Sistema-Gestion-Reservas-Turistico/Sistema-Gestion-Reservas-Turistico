from pydantic import BaseModel, ConfigDict, Field, StrictInt

from app.api.responses import ApiErrorResponse, ApiResponse


class AsignarConductorRequest(BaseModel):
    """Cuerpo de PUT /api/v1/transporte/vehiculos/{id_vehiculo}/conductor.

    Los campos son opcionales en el esquema para que el caso de uso responda
    400 con un mensaje que diga cuál falta.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {"id_conductor": 3, "fecha_inicio": "2027-02-05", "fecha_fin": "2027-02-08"}
        }
    )

    id_conductor: StrictInt | None = Field(
        default=None, description="Obligatorio. Usuario activo con rol Conductor."
    )
    fecha_inicio: str | None = Field(default=None, description="Obligatoria. YYYY-MM-DD.")
    fecha_fin: str | None = Field(
        default=None, description="Obligatoria. YYYY-MM-DD; no anterior a fecha_inicio."
    )


class AsignacionConductorDataSchema(BaseModel):
    id_vehiculo: int
    placa: str
    id_conductor: int
    nombre_conductor: str
    fecha_inicio: str
    fecha_fin: str
    estado_asignacion: str


class AsignacionConductorResponseSchema(ApiResponse[AsignacionConductorDataSchema]):
    pass


class ErrorAsignacionConductorResponseSchema(ApiErrorResponse):
    pass
