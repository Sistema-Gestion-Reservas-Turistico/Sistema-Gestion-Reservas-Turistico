from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.autorizacion import autorizar_conductor_jwt
from app.api.dependencies.transporte_rutas import obtener_caso_consultar_mapa_ruta
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.mapa_ruta import (
    ErrorMapaRutaResponseSchema,
    MapaRutaDataSchema,
    MapaRutaResponseSchema,
)
from app.domain.exceptions.mapa_ruta import (
    IdentificadorRutaInvalidoError,
    PersistenciaMapaRutaError,
    ProveedorMapasNoDisponibleError,
    RutaNoAsignadaAlConductorError,
    RutaNoEncontradaError,
    RutaSinParadasSuficientesError,
)
from app.services.use_cases.consultar_mapa_ruta import ConsultarMapaRutaUseCase


router = APIRouter(prefix="/api/v1/transporte/rutas", tags=["Transporte"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorMapaRutaResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.get(
    "/{id_ruta}/mapa",
    response_model=MapaRutaResponseSchema,
    summary="Visualizar mapa de la ruta",
    description=(
        "Muestra al conductor el recorrido que debe cumplir. Devuelve los "
        "datos de la ruta, su distancia y duración estimada, las paradas con "
        "coordenadas en orden y la `url_mapa` del trazado.\n\n"
        "**Entrada:** `id_ruta` (entero positivo en la ruta).\n\n"
        "**Seguridad:** requiere JWT con rol **Conductor** y que la ruta esté "
        "asignada a un vehículo del conductor autenticado.\n\n"
        "**Dependencia externa:** el trazado se calcula con API_GoogleMaps "
        "(TEC-05) desde el backend; la llave del proveedor nunca llega al "
        "frontend. Si el proveedor no responde se devuelve 503."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": MapaRutaResponseSchema,
            "description": "Trazado de la ruta asignada al conductor.",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Consulta del mapa de la ruta exitosa",
                        "data": {
                            "id_ruta": 44,
                            "nombre": "Armenia - Salento",
                            "distancia_km": 24.8,
                            "duracion_estimada_min": 45,
                            "puntos": [
                                {
                                    "orden": 1,
                                    "nombre": "Terminal de Armenia",
                                    "latitud": 4.5339,
                                    "longitud": -75.6811,
                                },
                                {
                                    "orden": 2,
                                    "nombre": "Reserva Natural Demo",
                                    "latitud": 4.6372,
                                    "longitud": -75.5712,
                                },
                            ],
                            "url_mapa": (
                                "https://www.google.com/maps/dir/?api=1"
                                "&origin=4.5339%2C-75.6811"
                                "&destination=4.6372%2C-75.5712&travelmode=driving"
                            ),
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "El identificador debe ser un entero positivo.",
            "El identificador de la ruta no es válido",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_403_FORBIDDEN: _error_doc(
            "El rol no es Conductor o la ruta no está asignada a un vehículo "
            "del conductor.",
            "La ruta no está asignada a un vehículo del conductor autenticado",
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "La ruta no existe.", "No existe una ruta con el identificador indicado"
        ),
        status.HTTP_409_CONFLICT: _error_doc(
            "La ruta tiene menos de dos paradas con coordenadas.",
            "La ruta no tiene al menos dos paradas con coordenadas para trazar el mapa",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "Falla de la base de datos o de API_GoogleMaps.",
            "No fue posible consultar el mapa de la ruta",
        ),
    },
)
def consultar_mapa_ruta(
    id_ruta: str = Path(
        ...,
        description="Identificador entero positivo de la ruta.",
        json_schema_extra={"type": "integer"},
    ),
    id_conductor: int = Depends(autorizar_conductor_jwt),
    caso: ConsultarMapaRutaUseCase = Depends(obtener_caso_consultar_mapa_ruta),
) -> MapaRutaResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_ruta, id_conductor)
    except IdentificadorRutaInvalidoError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except RutaNoAsignadaAlConductorError as error:
        return _error(status.HTTP_403_FORBIDDEN, str(error))
    except RutaNoEncontradaError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except RutaSinParadasSuficientesError as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except (PersistenciaMapaRutaError, ProveedorMapasNoDisponibleError) as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return MapaRutaResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=MapaRutaDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
