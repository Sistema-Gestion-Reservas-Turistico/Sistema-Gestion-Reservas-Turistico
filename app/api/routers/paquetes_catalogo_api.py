from dataclasses import asdict

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse as RespuestaJSONSinProcesar

from app.api.dependencies.autorizacion import autenticar_jwt
from app.api.dependencies.paquetes import obtener_caso_consultar_catalogo_paquetes
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.catalogo_paquetes import (
    CatalogoCategoriaExigenciaDataSchema,
    CatalogoCategoriaExigenciaResponseSchema,
    CatalogoExigenciaDataSchema,
    CatalogoExigenciaResponseSchema,
    CatalogoPaquetesDataSchema,
    CatalogoPaquetesResponseSchema,
    ErrorCatalogoPaquetesResponseSchema,
)
from app.domain.exceptions.catalogo_paquetes import (
    CategoriaCatalogoInexistenteError,
    NivelExigenciaInexistenteError,
    PersistenciaCatalogoPaquetesError,
)
from app.domain.models.catalogo_paquetes import CatalogoPaquetesResponse
from app.services.use_cases.consultar_catalogo_paquetes import (
    ConsultarCatalogoPaquetesUseCase,
)


router = APIRouter(prefix="/api/v1/paquetes/catalogo", tags=["Paquetes turísticos"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorCatalogoPaquetesResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.get(
    "",
    response_model=CatalogoPaquetesResponseSchema,
    summary="Explorar paquetes por categoría y exigencia física",
    description=(
        "Permite al cliente descubrir viajes por temática. Devuelve solo los "
        "paquetes en estado **PUBLICADO** (HU-50); los borradores nunca "
        "aparecen.\n\n"
        "**Entrada:** `categoria` (opcional), código activo de la categoría "
        "TIPO_TURISMO (por ejemplo AVENTURA). Sin `categoria` se devuelven "
        "todos los paquetes publicados y `data.categoria` es `null`.\n\n"
        "**Salida:** `categoria`, `total`, `paquetes[id_paquete, nombre, "
        "categoria, nivel_exigencia, destino, duracion_dias, fecha_inicio, "
        "precio]`.\n\n"
        "Si ningún paquete coincide se responde 200 con lista vacía, "
        "`success: false` y `errorCode: NO_RESULTS`.\n\n"
        "**Filtro por exigencia física (HU-52):** `nivel_exigencia` "
        "(opcional), código activo de la categoría NIVEL_EXIGENCIA (BAJO, "
        "MEDIO o ALTO). Con este filtro la salida es `nivel_exigencia`, "
        "`total` y `paquetes` (mismos campos) y el mensaje es el de "
        "exigencia física. Si además se envía `categoria` se aplican ambos "
        "filtros y `data` trae las dos claves. Un nivel inexistente responde "
        "400 con «El nivel de exigencia indicado no existe en el catálogo de "
        "parámetros» y una falla de BD, 503 con «No fue posible consultar "
        "los paquetes por exigencia física».\n\n"
        "**Seguridad:** requiere un JWT válido de cualquier rol."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": CatalogoPaquetesResponseSchema,
            "description": "Catálogo consultado (puede no tener resultados).",
            "content": {
                "application/json": {
                    "examples": {
                        "con_resultados": {
                            "summary": "Paquetes de AVENTURA",
                            "value": {
                                "mensaje": "Consulta del catálogo de paquetes exitosa",
                                "data": {
                                    "categoria": "AVENTURA",
                                    "total": 1,
                                    "paquetes": [
                                        {
                                            "id_paquete": 301,
                                            "nombre": "Aventura en el Eje Cafetero",
                                            "categoria": "AVENTURA",
                                            "nivel_exigencia": "MEDIO",
                                            "destino": "Reserva Natural Demo",
                                            "duracion_dias": 4,
                                            "fecha_inicio": "2027-02-05",
                                            "precio": 23205000,
                                        }
                                    ],
                                },
                                "success": True,
                            },
                        },
                        "por_exigencia": {
                            "summary": "Paquetes de exigencia MEDIO (HU-52)",
                            "value": {
                                "mensaje": "Consulta del catálogo por exigencia física exitosa",
                                "data": {
                                    "nivel_exigencia": "MEDIO",
                                    "total": 1,
                                    "paquetes": [
                                        {
                                            "id_paquete": 301,
                                            "nombre": "Aventura en el Eje Cafetero",
                                            "categoria": "AVENTURA",
                                            "nivel_exigencia": "MEDIO",
                                            "destino": "Reserva Natural Demo",
                                            "duracion_dias": 4,
                                            "fecha_inicio": "2027-02-05",
                                            "precio": 23205000,
                                        }
                                    ],
                                },
                                "success": True,
                            },
                        },
                        "exigencia_sin_resultados": {
                            "summary": "Nivel sin paquetes publicados (HU-52)",
                            "value": {
                                "mensaje": "No existen paquetes publicados para el nivel de exigencia indicado",
                                "data": {"nivel_exigencia": "ALTO", "total": 0, "paquetes": []},
                                "success": False,
                            },
                        },
                        "sin_resultados": {
                            "summary": "Categoría sin paquetes publicados",
                            "value": {
                                "mensaje": "No existen paquetes publicados para la categoría indicada",
                                "data": {"categoria": "ECOTURISMO", "total": 0, "paquetes": []},
                                "success": False,
                            },
                        },
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "La categoría o el nivel de exigencia no existen o no están activos en parámetros.",
            "La categoría indicada no existe en el catálogo de parámetros",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible consultar el catálogo de paquetes",
        ),
    },
)
def consultar_catalogo_paquetes(
    categoria: str | None = Query(
        default=None,
        description="Código de la categoría TIPO_TURISMO (por ejemplo AVENTURA).",
        examples=["AVENTURA"],
    ),
    nivel_exigencia: str | None = Query(
        default=None,
        description="Código de la categoría NIVEL_EXIGENCIA (BAJO, MEDIO o ALTO).",
        examples=["MEDIO"],
    ),
    _: dict = Depends(autenticar_jwt),
    caso: ConsultarCatalogoPaquetesUseCase = Depends(
        obtener_caso_consultar_catalogo_paquetes
    ),
) -> CatalogoPaquetesResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(categoria, nivel_exigencia)
    except (CategoriaCatalogoInexistenteError, NivelExigenciaInexistenteError) as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except PersistenciaCatalogoPaquetesError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    if respuesta.data.nivel_exigencia is not None:
        return _respuesta_por_exigencia(respuesta)
    return CatalogoPaquetesResponseSchema(
        success=respuesta.success,
        message=respuesta.mensaje,
        errorCode=None if respuesta.success else "NO_RESULTS",
        data=CatalogoPaquetesDataSchema(**asdict(respuesta.data)),
    )


def _respuesta_por_exigencia(respuesta: CatalogoPaquetesResponse) -> RespuestaJSONSinProcesar:
    """HU-52: ``data`` lleva ``nivel_exigencia`` (y ``categoria`` si se combinó).

    Se arma aparte para no cambiar el contrato de HU-51 cuando no se filtra
    por nivel.
    """
    data = asdict(respuesta.data)
    if data["categoria"] is None:
        data.pop("categoria")
        esquema, data_esquema = CatalogoExigenciaResponseSchema, CatalogoExigenciaDataSchema
    else:
        esquema = CatalogoCategoriaExigenciaResponseSchema
        data_esquema = CatalogoCategoriaExigenciaDataSchema
    cuerpo = esquema(
        success=respuesta.success,
        message=respuesta.mensaje,
        errorCode=None if respuesta.success else "NO_RESULTS",
        data=data_esquema(**data),
    )
    # Ya está en formato TECH-01: el JSONResponse propio lo traduciría al inglés.
    return RespuestaJSONSinProcesar(status_code=status.HTTP_200_OK, content=cuerpo.model_dump(mode="json"))


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
