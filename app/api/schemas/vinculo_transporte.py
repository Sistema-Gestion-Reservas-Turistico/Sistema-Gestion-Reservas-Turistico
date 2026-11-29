from pydantic import BaseModel, ConfigDict, Field, StrictInt

from app.api.responses import ApiErrorResponse, ApiResponse


class VincularTransporteRequest(BaseModel):
    """Cuerpo de POST /api/v1/paquetes/admin/{id_paquete}/transporte.

    Los campos son opcionales en el esquema para que el caso de uso responda
    400 "Debe indicar la ruta y el vehículo a vincular" si falta alguno.
    """

    model_config = ConfigDict(json_schema_extra={"example": {"id_ruta": 44, "id_vehiculo": 18}})

    id_ruta: StrictInt | None = Field(default=None, description="Ruta registrada (NEW-03).")
    id_vehiculo: StrictInt | None = Field(
        default=None, description="Vehículo ACTIVO con capacidad >= cupo_maximo (HU-21)."
    )


class VinculoTransporteDataSchema(BaseModel):
    id_paquete: int
    id_ruta: int
    id_vehiculo: int
    placa: str
    capacidad: int
    fecha_inicio: str
    fecha_fin: str
    estado_vinculo: str


class VinculoTransporteResponseSchema(ApiResponse[VinculoTransporteDataSchema]):
    pass


class ErrorVinculoTransporteResponseSchema(ApiErrorResponse):
    pass
