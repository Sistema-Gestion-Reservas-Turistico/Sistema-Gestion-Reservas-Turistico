from pydantic import BaseModel, ConfigDict

from app.api.responses import ApiErrorResponse, ApiResponse


class ActualizarDisponibilidadMunicipioRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    habilitado: bool


class DisponibilidadMunicipioDataSchema(BaseModel):
    id_municipio: int
    nombre: str
    id_departamento: int
    habilitado: bool
    fecha_actualizacion: str


class DisponibilidadMunicipioResponseSchema(ApiResponse[DisponibilidadMunicipioDataSchema]):
    pass


class ErrorDisponibilidadMunicipioResponseSchema(ApiErrorResponse):
    pass
