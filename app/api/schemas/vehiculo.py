from pydantic import BaseModel, ConfigDict, Field, StrictInt

from app.api.responses import ApiErrorResponse, ApiResponse


class RegistrarVehiculoRequest(BaseModel):
    """Cuerpo de POST /api/v1/transporte/vehiculos.

    Los campos son opcionales en el esquema para que el caso de uso valide
    cada uno y responda 400 con un mensaje que indique cuál falló.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "placa": "ABC123",
                "marca": "Chevrolet",
                "modelo_anio": 2023,
                "capacidad": 35,
                "tipo_vehiculo": "BUS",
            }
        }
    )

    placa: str | None = Field(
        default=None, description="Formato AAA123 (tres letras y tres números). Única."
    )
    marca: str | None = Field(default=None, description="Marca del vehículo.")
    modelo_anio: StrictInt | None = Field(default=None, description="Año del modelo.")
    capacidad: StrictInt | None = Field(
        default=None, description="Número de pasajeros; entero mayor a 0."
    )
    tipo_vehiculo: str | None = Field(
        default=None, description="Código activo de la categoría TIPO_VEHICULO."
    )


class VehiculoDataSchema(BaseModel):
    id_vehiculo: int
    placa: str
    marca: str
    modelo_anio: int
    capacidad: int
    tipo_vehiculo: str
    estado: str


class RegistrarVehiculoResponseSchema(ApiResponse[VehiculoDataSchema]):
    pass


class ErrorVehiculoResponseSchema(ApiErrorResponse):
    pass
