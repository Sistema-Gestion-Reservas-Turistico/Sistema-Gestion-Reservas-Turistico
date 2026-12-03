from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.alojamientos import obtener_caso_consultar_mapa_alojamiento
from app.api.dependencies.autorizacion import autenticar_jwt
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.mapa_alojamiento import (
    ErrorMapaAlojamientoResponseSchema,
    MapaAlojamientoDataSchema,
    MapaAlojamientoResponseSchema,
)
from app.domain.exceptions.alojamiento import IdentificadorAlojamientoInvalidoError
from app.domain.exceptions.asignacion_alojamiento import AlojamientoActivoNoEncontradoError
from app.domain.exceptions.mapa_alojamiento import (
    PersistenciaMapaAlojamientoError,
    ProveedorMapaAlojamientoNoDisponibleError,
)
from app.services.use_cases.consultar_mapa_alojamiento import ConsultarMapaAlojamientoUseCase


router = APIRouter(prefix="/api/v1/alojamiento/catalogo", tags=["Alojamientos"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorMapaAlojamientoResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.get(
    "/{id_alojamiento}/mapa",
    response_model=MapaAlojamientoResponseSchema,
    summary="Visualizar ubicación del alojamiento en el mapa",
    description=(
        "Muestra dónde queda el hotel respecto a las actividades del paquete.\n\n"
        "**Entrada:** `id_alojamiento` (ruta).\n\n"
        "**Salida:** `id_alojamiento`, `nombre`, `coordenadas{latitud, "
        "longitud}` y `url_mapa`.\n\n"
        "El alojamiento debe estar activo, igual que en su ficha (HU-33). La "
        "posición sale de las coordenadas registradas en NEW-02 y la "
        "`url_mapa` se genera con **API_GoogleMaps** (TEC-05) desde el "
        "backend; la llave del proveedor nunca llega al cliente. Si el "
        "alojamiento no tiene coordenadas se responde 200 con `coordenadas` y "
        "`url_mapa` en null, `success: false` y `errorCode: NO_RESULTS`. Si "
        "API_GoogleMaps no responde se devuelve 503.\n\n"
        "**Seguridad:** requiere un JWT válido."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": MapaAlojamientoResponseSchema,
            "description": "Mapa del alojamiento (o aviso de que no tiene coordenadas).",
            "content": {
                "application/json": {
                    "examples": {
                        "con_coordenadas": {
                            "summary": "Hotel con coordenadas",
                            "value": {
                                "mensaje": "Consulta de mapa del alojamiento exitosa",
                                "data": {
                                    "id_alojamiento": 27,
                                    "nombre": "Hotel Aliado Central",
                                    "coordenadas": {"latitud": 4.535, "longitud": -75.6757},
                                    "url_mapa": "https://www.google.com/maps?q=4.535,-75.6757",
                                },
                                "success": True,
                            },
                        },
                        "sin_coordenadas": {
                            "summary": "Alojamiento sin coordenadas",
                            "value": {
                                "mensaje": "El alojamiento no tiene coordenadas registradas",
                                "data": {
                                    "id_alojamiento": 28,
                                    "nombre": "Hostal Sin Mapa",
                                    "coordenadas": None,
                                    "url_mapa": None,
                                },
                                "success": False,
                            },
                        },
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Identificador con formato inválido.", "El identificador del alojamiento no es válido"
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El alojamiento no existe o no está activo.",
            "No existe un alojamiento activo con el identificador indicado",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos o API_GoogleMaps no están disponibles.",
            "No fue posible consultar el mapa del alojamiento",
        ),
    },
)
def consultar_mapa_alojamiento(
    id_alojamiento: str = Path(
        ...,
        description="Identificador entero positivo del alojamiento.",
        json_schema_extra={"type": "integer"},
    ),
    _: dict = Depends(autenticar_jwt),
    caso: ConsultarMapaAlojamientoUseCase = Depends(obtener_caso_consultar_mapa_alojamiento),
) -> MapaAlojamientoResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_alojamiento)
    except IdentificadorAlojamientoInvalidoError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except AlojamientoActivoNoEncontradoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except (PersistenciaMapaAlojamientoError, ProveedorMapaAlojamientoNoDisponibleError) as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return MapaAlojamientoResponseSchema(
        success=respuesta.success,
        message=respuesta.mensaje,
        errorCode=None if respuesta.success else "NO_RESULTS",
        data=MapaAlojamientoDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
