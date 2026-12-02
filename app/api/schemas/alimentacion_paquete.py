from pydantic import BaseModel, ConfigDict, Field, StrictInt

from app.api.responses import ApiErrorResponse, ApiResponse


class AsociarAlimentacionRequest(BaseModel):
    """Cuerpo de POST /api/v1/paquetes/admin/{id_paquete}/alimentacion.

    Los campos son opcionales en el esquema para que el caso de uso responda
    400 con un mensaje que diga cuál falló.
    """

    model_config = ConfigDict(
        json_schema_extra={"example": {"id_restaurante": 12, "tipo_alimentacion": "DESAYUNO", "dias": 4}}
    )

    id_restaurante: StrictInt | None = Field(default=None, description="Obligatorio. Restaurante aliado activo.")
    tipo_alimentacion: str | None = Field(
        default=None, description="Obligatorio. Código activo de TIPO_ALIMENTACION."
    )
    dias: StrictInt | None = Field(
        default=None,
        description="Opcional. Entre 1 y la duración del paquete; por defecto, la duración.",
    )


class AlimentacionPaqueteDataSchema(BaseModel):
    id_paquete: int
    id_restaurante: int
    nombre_restaurante: str
    tipo_alimentacion: str
    dias: int
    estado_asignacion: str


class AlimentacionPaqueteResponseSchema(ApiResponse[AlimentacionPaqueteDataSchema]):
    pass


class ErrorAlimentacionPaqueteResponseSchema(ApiErrorResponse):
    pass
