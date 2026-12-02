from pydantic import BaseModel, ConfigDict, Field

from app.api.responses import ApiErrorResponse, ApiResponse


class RegistrarPersonalRequest(BaseModel):
    """Cuerpo de POST /api/v1/transporte/personal.

    Los campos son opcionales en el esquema para que el caso de uso responda
    400 con un mensaje que diga cuál falló.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "documento": "80123456",
                "nombre": "Carlos Rojas",
                "correo": "carlos.rojas@correo.com",
                "telefono": "3104567890",
                "rol": "CONDUCTOR",
                "licencia_conduccion": "C2-8801",
            }
        }
    )

    documento: str | None = Field(default=None, description="Cédula: 5 a 15 dígitos.")
    nombre: str | None = Field(default=None, description="Máximo 100 caracteres.")
    correo: str | None = Field(default=None)
    telefono: str | None = Field(default=None, description="7 a 15 dígitos, con + opcional.")
    rol: str | None = Field(default=None, description="CONDUCTOR o GUIA.")
    licencia_conduccion: str | None = Field(default=None, description="Obligatoria para conductores.")


class CambiarEstadoPersonalRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {"estado": "INACTIVO"}})

    estado: str | None = Field(default=None, description="ACTIVO o INACTIVO.")


class PersonalOperativoDataSchema(BaseModel):
    id_personal: int
    id_usuario: int
    nombre: str
    rol: str = Field(description="CONDUCTOR o GUIA.")
    estado: str = Field(description="ACTIVO o INACTIVO.")


class PersonalOperativoResponseSchema(ApiResponse[PersonalOperativoDataSchema]):
    pass


class ErrorPersonalOperativoResponseSchema(ApiErrorResponse):
    pass
