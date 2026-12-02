from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt

from app.api.responses import ApiErrorResponse, ApiResponse


class RegistrarCargoRequest(BaseModel):
    """Cuerpo de POST /api/v1/alojamiento/huespedes/{id_huesped}/cargos.

    Los campos son opcionales en el esquema para que el caso de uso responda
    400 con un mensaje que diga cuál falló. ``monto`` es estricto: "35000"
    (texto) no se convierte en número.
    """

    model_config = ConfigDict(json_schema_extra={"example": {"concepto": "Minibar", "monto": 35000}})

    concepto: str | None = Field(default=None, description="Obligatorio. Máximo 100 caracteres.")
    monto: StrictInt | StrictFloat | None = Field(
        default=None, description="Obligatorio. Número mayor a 0, en pesos colombianos (sin decimales)."
    )


class CargoHuespedDataSchema(BaseModel):
    id_cargo: int
    id_huesped: int
    concepto: str
    monto: int
    total_cargos: int = Field(description="Suma de todos los cargos registrados del huésped.")
    moneda: str


class CargoHuespedResponseSchema(ApiResponse[CargoHuespedDataSchema]):
    pass


class ErrorCargoHuespedResponseSchema(ApiErrorResponse):
    pass
