from pydantic import BaseModel, model_serializer

from app.api.responses import ApiErrorResponse, ApiResponse


class MunicipioEstructuraItemSchema(BaseModel):
    id: int
    nombre: str
    habilitado: bool


class DepartamentoEstructuraItemSchema(BaseModel):
    id: int
    nombre: str
    municipios: list[MunicipioEstructuraItemSchema]


class EstructuraTerritorialDataSchema(BaseModel):
    id_pais: int
    nombre: str | None = None
    total_departamentos: int
    total_municipios: int
    departamentos: list[DepartamentoEstructuraItemSchema]

    @model_serializer(mode="wrap")
    def _omitir_nombre_nulo(self, handler):
        # Si el país no tiene nombre registrado, el campo se omite en la
        # respuesta en lugar de enviarse como null.
        datos = handler(self)
        if datos.get("nombre") is None:
            datos.pop("nombre", None)
        return datos


class EstructuraTerritorialResponseSchema(ApiResponse[EstructuraTerritorialDataSchema]):
    pass


class ErrorEstructuraTerritorialResponseSchema(ApiErrorResponse):
    pass
