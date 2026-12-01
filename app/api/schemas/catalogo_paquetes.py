from pydantic import BaseModel

from app.api.responses import ApiErrorResponse, ApiResponse


class PaqueteCatalogoItemSchema(BaseModel):
    id_paquete: int
    nombre: str
    categoria: str
    nivel_exigencia: str
    destino: str
    duracion_dias: int
    fecha_inicio: str
    precio: int | float | None


class CatalogoPaquetesDataSchema(BaseModel):
    categoria: str | None
    total: int
    paquetes: list[PaqueteCatalogoItemSchema]


class CatalogoPaquetesResponseSchema(ApiResponse[CatalogoPaquetesDataSchema]):
    pass


class ErrorCatalogoPaquetesResponseSchema(ApiErrorResponse):
    pass


# ── HU-52: filtro por nivel de exigencia física ─────────────────────────


class CatalogoExigenciaDataSchema(BaseModel):
    nivel_exigencia: str
    total: int
    paquetes: list[PaqueteCatalogoItemSchema]


class CatalogoExigenciaResponseSchema(ApiResponse[CatalogoExigenciaDataSchema]):
    pass


class CatalogoCategoriaExigenciaDataSchema(BaseModel):
    """Cuando se combinan ``categoria`` y ``nivel_exigencia``."""

    categoria: str
    nivel_exigencia: str
    total: int
    paquetes: list[PaqueteCatalogoItemSchema]


class CatalogoCategoriaExigenciaResponseSchema(
    ApiResponse[CatalogoCategoriaExigenciaDataSchema]
):
    pass
