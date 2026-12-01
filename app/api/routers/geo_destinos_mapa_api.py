from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.autorizacion import autenticar_jwt
from app.api.dependencies.destinos import obtener_caso_consultar_mapa_destino
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.mapa_destino import (
    ErrorMapaDestinoResponseSchema,
    MapaDestinoDataSchema,
    MapaDestinoResponseSchema,
)
from app.domain.exceptions.ficha_destino import (
    DestinoActivoNoEncontradoError,
    IdentificadorDestinoInvalidoError,
)
from app.domain.exceptions.mapa_destino import (
    PersistenciaMapaDestinoError,
    ProveedorMapaDestinoNoDisponibleError,
)
from app.services.use_cases.consultar_mapa_destino import ConsultarMapaDestinoUseCase


router = APIRouter(prefix="/api/v1/geo/destinos", tags=["Geografía"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorMapaDestinoResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.get(
    "/{id_destino}/mapa",
    response_model=MapaDestinoResponseSchema,
    summary="Visualizar destino en el mapa",
    description=(
        "Permite ver el destino en un mapa interactivo para saber dónde queda "
        "y cómo llegar.\n\n"
        "**Entrada:** `id_destino` (en la ruta).\n\n"
        "**Salida:** `id_destino`, `nombre`, `coordenadas{latitud, longitud}` "
        "y `url_mapa`.\n\n"
        "La posición sale de las coordenadas registradas en HU-12 y se "
        "consume **API_GoogleMaps** (TEC-05) para generar el mapa. La llave "
        "del proveedor se usa solo en el backend; el frontend recibe "
        "únicamente la `url_mapa`. Si el destino no tiene coordenadas se "
        "responde 200 con `success: false`, `errorCode: NO_RESULTS`, "
        "`coordenadas` y `url_mapa` en null.\n\n"
        "**Seguridad:** requiere un JWT válido."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": MapaDestinoResponseSchema,
            "description": "Mapa del destino, o aviso de que no tiene coordenadas.",
            "content": {
                "application/json": {
                    "examples": {
                        "con_coordenadas": {
                            "summary": "Destino con coordenadas registradas",
                            "value": {
                                "mensaje": "Consulta de mapa del destino exitosa",
                                "data": {
                                    "id_destino": 15,
                                    "nombre": "Reserva Natural Demo",
                                    "coordenadas": {"latitud": 4.6372, "longitud": -75.5712},
                                    "url_mapa": "https://www.google.com/maps?q=4.6372,-75.5712",
                                },
                                "success": True,
                            },
                        },
                        "sin_coordenadas": {
                            "summary": "Destino sin coordenadas registradas",
                            "value": {
                                "mensaje": "El destino no tiene coordenadas registradas",
                                "data": {
                                    "id_destino": 15,
                                    "nombre": "Reserva Natural Demo",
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
            "El identificador debe ser un entero positivo.",
            "El identificador del destino no es válido",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El destino no existe o está inactivo.",
            "No existe un destino activo con el identificador indicado",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos o API_GoogleMaps no responden.",
            "No fue posible consultar el mapa del destino",
        ),
    },
)
def consultar_mapa_destino(
    id_destino: str = Path(
        ...,
        description="Identificador entero positivo del destino.",
        json_schema_extra={"type": "integer"},
    ),
    _: dict = Depends(autenticar_jwt),
    caso: ConsultarMapaDestinoUseCase = Depends(obtener_caso_consultar_mapa_destino),
) -> MapaDestinoResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_destino)
    except IdentificadorDestinoInvalidoError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except DestinoActivoNoEncontradoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except (PersistenciaMapaDestinoError, ProveedorMapaDestinoNoDisponibleError) as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return MapaDestinoResponseSchema(
        success=respuesta.success,
        message=respuesta.mensaje,
        errorCode=None if respuesta.success else "NO_RESULTS",
        data=MapaDestinoDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
