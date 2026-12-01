from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.alojamientos import obtener_caso_consultar_servicios_alojamiento
from app.api.dependencies.autorizacion import autenticar_jwt
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.servicios_alojamiento import (
    ErrorServiciosAlojamientoResponseSchema,
    ServiciosAlojamientoDataSchema,
    ServiciosAlojamientoResponseSchema,
)
from app.domain.exceptions.alojamiento import IdentificadorAlojamientoInvalidoError
from app.domain.exceptions.asignacion_alojamiento import (
    AlojamientoActivoNoEncontradoError,
)
from app.domain.exceptions.servicios_alojamiento import (
    PersistenciaServiciosAlojamientoError,
)
from app.services.use_cases.consultar_servicios_alojamiento import (
    ConsultarServiciosAlojamientoUseCase,
)


router = APIRouter(prefix="/api/v1/alojamiento/catalogo", tags=["Alojamientos"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorServiciosAlojamientoResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.get(
    "/{id_alojamiento}/servicios",
    response_model=ServiciosAlojamientoResponseSchema,
    summary="Consultar servicios del hotel",
    description=(
        "Muestra las comodidades del hotel de forma visual.\n\n"
        "**Entrada:** `id_alojamiento` (en la ruta).\n\n"
        "**Salida:** `id_alojamiento`, `total` y `servicios[codigo, nombre, "
        "icono]`, ordenados alfabéticamente por nombre.\n\n"
        "El nombre sale de la categoría de parámetros **SERVICIO_ALOJAMIENTO** "
        "y el ícono se configura por código; un servicio sin ícono usa el "
        "genérico `check`. Un hotel sin servicios responde 200 con lista "
        "vacía, `success: false` y `errorCode: NO_RESULTS`.\n\n"
        "**Seguridad:** requiere un JWT válido."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": ServiciosAlojamientoResponseSchema,
            "description": "Servicios del hotel (puede no tener ninguno).",
            "content": {
                "application/json": {
                    "examples": {
                        "con_servicios": {
                            "summary": "Hotel con tres servicios",
                            "value": {
                                "mensaje": "Consulta de servicios exitosa",
                                "data": {
                                    "id_alojamiento": 27,
                                    "total": 3,
                                    "servicios": [
                                        {"codigo": "DESAYUNO", "nombre": "Desayuno incluido", "icono": "cafe"},
                                        {"codigo": "PISCINA", "nombre": "Piscina", "icono": "piscina"},
                                        {"codigo": "WIFI", "nombre": "Wi-Fi gratuito", "icono": "wifi"},
                                    ],
                                },
                                "success": True,
                            },
                        },
                        "sin_servicios": {
                            "summary": "Hotel sin servicios",
                            "value": {
                                "mensaje": "El alojamiento no tiene servicios registrados",
                                "data": {"id_alojamiento": 28, "total": 0, "servicios": []},
                                "success": False,
                            },
                        },
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "El identificador debe ser un entero positivo.",
            "El identificador del alojamiento no es válido",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El alojamiento no existe o está inactivo.",
            "No existe un alojamiento activo con el identificador indicado",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible consultar los servicios del alojamiento",
        ),
    },
)
def consultar_servicios_alojamiento(
    id_alojamiento: str = Path(
        ...,
        description="Identificador entero positivo del alojamiento.",
        json_schema_extra={"type": "integer"},
    ),
    _: dict = Depends(autenticar_jwt),
    caso: ConsultarServiciosAlojamientoUseCase = Depends(
        obtener_caso_consultar_servicios_alojamiento
    ),
) -> ServiciosAlojamientoResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_alojamiento)
    except IdentificadorAlojamientoInvalidoError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except AlojamientoActivoNoEncontradoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except PersistenciaServiciosAlojamientoError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return ServiciosAlojamientoResponseSchema(
        success=respuesta.success,
        message=respuesta.mensaje,
        errorCode=None if respuesta.success else "NO_RESULTS",
        data=ServiciosAlojamientoDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
