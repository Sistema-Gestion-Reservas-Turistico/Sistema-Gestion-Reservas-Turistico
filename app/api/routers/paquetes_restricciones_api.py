from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.autorizacion import autenticar_jwt
from app.api.dependencies.paquetes import obtener_caso_consultar_restricciones
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.restricciones_categoria import (
    ErrorRestriccionesCategoriaResponseSchema,
    RestriccionesCategoriaDataSchema,
    RestriccionesCategoriaResponseSchema,
)
from app.domain.exceptions.catalogo_paquetes import CategoriaCatalogoInexistenteError
from app.domain.exceptions.restricciones_categoria import (
    FormatoCategoriaInvalidoError,
    PersistenciaRestriccionesError,
)
from app.services.use_cases.consultar_restricciones_categoria import (
    ConsultarRestriccionesCategoriaUseCase,
)


router = APIRouter(prefix="/api/v1/paquetes/catalogo", tags=["Paquetes turísticos"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorRestriccionesCategoriaResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.get(
    "/categorias/{categoria}/restricciones",
    response_model=RestriccionesCategoriaResponseSchema,
    summary="Consultar restricciones del viaje",
    description=(
        "Permite al cliente verificar si el viaje es apto para su grupo antes "
        "de reservar.\n\n"
        "**Entrada:** `categoria` (en la ruta; código de TIPO_TURISMO, p. ej. "
        "AVENTURA).\n\n"
        "**Salida:** `categoria`, `edad_minima`, `edad_maxima_sugerida` (null "
        "si no hay rango definido) y `restricciones`.\n\n"
        "La categoría debe ser un valor activo de la categoría de parámetros "
        "TIPO_TURISMO. Sin restricciones se responde 200 con lista vacía, "
        "`success: false` y `errorCode: NO_RESULTS`.\n\n"
        "**Seguridad:** requiere un JWT válido."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": RestriccionesCategoriaResponseSchema,
            "description": "Restricciones de la categoría (puede no tener ninguna).",
            "content": {
                "application/json": {
                    "examples": {
                        "con_restricciones": {
                            "summary": "AVENTURA con rango de edad y dos restricciones",
                            "value": {
                                "mensaje": "Consulta de restricciones exitosa",
                                "data": {
                                    "categoria": "AVENTURA",
                                    "edad_minima": 12,
                                    "edad_maxima_sugerida": 65,
                                    "restricciones": [
                                        "No apto para personas con problemas cardíacos",
                                        "Se requiere buena condición física",
                                    ],
                                },
                                "success": True,
                            },
                        },
                        "sin_restricciones": {
                            "summary": "Categoría sin restricciones",
                            "value": {
                                "mensaje": "La categoría no tiene restricciones registradas",
                                "data": {
                                    "categoria": "ECOTURISMO",
                                    "edad_minima": None,
                                    "edad_maxima_sugerida": None,
                                    "restricciones": [],
                                },
                                "success": False,
                            },
                        },
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "La categoría tiene caracteres no permitidos.",
            "La categoría solo admite letras mayúsculas, números y guion bajo",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "La categoría no existe en parámetros.",
            "La categoría indicada no existe en el catálogo de parámetros",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible consultar las restricciones de la categoría",
        ),
    },
)
def consultar_restricciones(
    categoria: str = Path(
        ...,
        description="Código de TIPO_TURISMO: letras mayúsculas, números y guion bajo.",
        examples=["AVENTURA"],
    ),
    _: dict = Depends(autenticar_jwt),
    caso: ConsultarRestriccionesCategoriaUseCase = Depends(
        obtener_caso_consultar_restricciones
    ),
) -> RestriccionesCategoriaResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(categoria)
    except FormatoCategoriaInvalidoError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except CategoriaCatalogoInexistenteError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except PersistenciaRestriccionesError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return RestriccionesCategoriaResponseSchema(
        success=respuesta.success,
        message=respuesta.mensaje,
        errorCode=None if respuesta.success else "NO_RESULTS",
        data=RestriccionesCategoriaDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
