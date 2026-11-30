from pydantic import BaseModel, ConfigDict, Field, StrictInt

from app.api.responses import ApiErrorResponse, ApiResponse


class AsignarVehiculoRequest(BaseModel):
    """Cuerpo de POST /api/v1/transporte/asignaciones.

    Los campos son opcionales en el esquema para que el caso de uso responda
    400 con "Debe indicar el vehículo, el paquete y la ruta".
    """

    model_config = ConfigDict(
        json_schema_extra={"example": {"id_vehiculo": 1, "id_paquete": 303, "id_ruta": 44}}
    )

    id_vehiculo: StrictInt | None = Field(
        default=None, description="Obligatorio. Vehículo ACTIVO con capacidad ≥ cupo del paquete."
    )
    id_paquete: StrictInt | None = Field(
        default=None, description="Obligatorio. Paquete en estado BORRADOR."
    )
    id_ruta: StrictInt | None = Field(
        default=None, description="Obligatorio. Ruta registrada (NEW-03)."
    )


class AsignacionVehiculoDataSchema(BaseModel):
    id_asignacion: int
    id_vehiculo: int
    placa: str
    id_paquete: int
    id_ruta: int
    fecha_inicio: str = Field(description="YYYY-MM-DD; fecha de inicio del paquete.")
    fecha_fin: str = Field(description="YYYY-MM-DD; fecha de fin del paquete.")
    estado: str


class AsignacionVehiculoResponseSchema(ApiResponse[AsignacionVehiculoDataSchema]):
    pass


class ErrorAsignacionVehiculoResponseSchema(ApiErrorResponse):
    pass
