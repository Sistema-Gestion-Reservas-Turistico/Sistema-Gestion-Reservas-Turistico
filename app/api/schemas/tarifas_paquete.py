from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt

from app.api.responses import ApiErrorResponse, ApiResponse


Monto = StrictInt | StrictFloat


class RegistrarTarifasRequest(BaseModel):
    """Cuerpo de PUT /api/v1/paquetes/admin/{id_paquete}/tarifas.

    Los campos son opcionales en el esquema para que el caso de uso responda
    400 con un mensaje que diga cuál falló.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "costo_transporte": 4500000,
                "costo_alojamiento": 12000000,
                "costo_alimentacion": 3000000,
                "moneda": "COP",
            }
        }
    )

    costo_transporte: Monto | None = Field(default=None, description="Obligatorio; mayor o igual a 0.")
    costo_alojamiento: Monto | None = Field(default=None, description="Obligatorio; mayor o igual a 0.")
    costo_alimentacion: Monto | None = Field(
        default=None,
        description="Obligatorio solo si el paquete tiene plan de alimentación (HU-49).",
    )
    moneda: str | None = Field(default=None, description="Obligatoria; debe ser COP.")


class TarifasPaqueteDataSchema(BaseModel):
    id_paquete: int
    costo_transporte: int | float
    costo_alojamiento: int | float
    costo_alimentacion: int | float = Field(description="0 si el paquete no tiene plan de alimentación.")
    moneda: str
    subtotal_parcial: int | float = Field(description="Suma de los tres costos, sin impuestos.")
    estado_tarifas: str


class TarifasPaqueteResponseSchema(ApiResponse[TarifasPaqueteDataSchema]):
    pass


class ErrorTarifasPaqueteResponseSchema(ApiErrorResponse):
    pass
