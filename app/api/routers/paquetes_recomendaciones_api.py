from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.autorizacion import autenticar_jwt
from app.api.dependencies.paquetes import obtener_caso_consultar_recomendaciones
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.recomendaciones_paquete import (
    ErrorRecomendacionesPaqueteResponseSchema,
    RecomendacionesPaqueteDataSchema,
    RecomendacionesPaqueteResponseSchema,
)
from app.domain.exceptions.paquete_turistico import IdentificadorPaqueteInvalidoError
from app.domain.exceptions.recomendaciones_paquete import (
    PaquetePublicadoNoEncontradoError,
    PersistenciaRecomendacionesError,
)
from app.services.use_cases.consultar_recomendaciones_paquete import (
    ConsultarRecomendacionesPaqueteUseCase,
)


router = APIRouter(prefix="/api/v1/paquetes/catalogo", tags=["Paquetes turísticos"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorRecomendacionesPaqueteResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.get(
    "/{id_paquete}/recomendaciones",
    response_model=RecomendacionesPaqueteResponseSchema,
    summary="Consultar recomendaciones e indumentaria",
    description=(
        "Ayuda al cliente a preparar su equipaje según el destino y la "
        "actividad.\n\n"
        "**Entrada:** `id_paquete` (en la ruta).\n\n"
        "**Salida:** `id_paquete`, `total` y `recomendaciones[tipo, "
        "descripcion]`, agrupadas por tipo: primero ROPA, luego CALZADO y "
        "luego EQUIPO.\n\n"
        "Solo se consultan paquetes **PUBLICADOS**. Las recomendaciones se "
        "registran al estructurar el paquete (`recomendaciones` en "
        "`POST /api/v1/paquetes/admin`, HU-46). Sin recomendaciones se "
        "responde 200 con lista vacía, `success: false` y `errorCode: "
        "NO_RESULTS`.\n\n"
        "**Seguridad:** requiere un JWT válido."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": RecomendacionesPaqueteResponseSchema,
            "description": "Recomendaciones del paquete (puede no tener ninguna).",
            "content": {
                "application/json": {
                    "examples": {
                        "con_recomendaciones": {
                            "summary": "Chaqueta, botas y linterna",
                            "value": {
                                "mensaje": "Consulta de recomendaciones exitosa",
                                "data": {
                                    "id_paquete": 301,
                                    "total": 3,
                                    "recomendaciones": [
                                        {"tipo": "ROPA", "descripcion": "Chaqueta impermeable"},
                                        {"tipo": "CALZADO", "descripcion": "Botas de senderismo"},
                                        {"tipo": "EQUIPO", "descripcion": "Linterna frontal"},
                                    ],
                                },
                                "success": True,
                            },
                        },
                        "sin_recomendaciones": {
                            "summary": "Paquete sin recomendaciones",
                            "value": {
                                "mensaje": "El paquete no tiene recomendaciones registradas",
                                "data": {"id_paquete": 302, "total": 0, "recomendaciones": []},
                                "success": False,
                            },
                        },
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "El identificador debe ser numérico.",
            "El identificador del paquete no es válido",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El paquete no existe o no está publicado.",
            "No existe un paquete publicado con el identificador indicado",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible consultar las recomendaciones del paquete",
        ),
    },
)
def consultar_recomendaciones(
    id_paquete: str = Path(
        ...,
        description="Identificador numérico del paquete.",
        json_schema_extra={"type": "integer"},
    ),
    _: dict = Depends(autenticar_jwt),
    caso: ConsultarRecomendacionesPaqueteUseCase = Depends(
        obtener_caso_consultar_recomendaciones
    ),
) -> RecomendacionesPaqueteResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_paquete)
    except IdentificadorPaqueteInvalidoError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except PaquetePublicadoNoEncontradoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except PersistenciaRecomendacionesError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return RecomendacionesPaqueteResponseSchema(
        success=respuesta.success,
        message=respuesta.mensaje,
        errorCode=None if respuesta.success else "NO_RESULTS",
        data=RecomendacionesPaqueteDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
