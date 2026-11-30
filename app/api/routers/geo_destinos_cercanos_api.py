from dataclasses import asdict

from fastapi import APIRouter, Depends, Query, status

from app.api.dependencies.autorizacion import autenticar_jwt
from app.api.dependencies.destinos import obtener_caso_consultar_destinos_cercanos
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.destinos_cercanos import (
    DestinosCercanosDataSchema,
    DestinosCercanosResponseSchema,
    ErrorDestinosCercanosResponseSchema,
)
from app.domain.exceptions.destinos_cercanos import (
    ParametroCercaniaInvalidoError,
    PersistenciaDestinosCercanosError,
)
from app.services.use_cases.consultar_destinos_cercanos import (
    ConsultarDestinosCercanosUseCase,
)


router = APIRouter(prefix="/api/v1/geo/destinos", tags=["Geografía"])

_REFERENCIA = {"latitud": 4.5339, "longitud": -75.6811}


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorDestinosCercanosResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.get(
    "/cercanos",
    response_model=DestinosCercanosResponseSchema,
    summary="Buscar destinos cercanos",
    description=(
        "Sugiere los destinos más próximos a la ubicación de referencia del "
        "cliente para descubrir opciones de viaje.\n\n"
        "**Entrada (query):** `latitud` y `longitud` (obligatorias), "
        "`radio_km` (opcional, por defecto 50) y `limite` (opcional, por "
        "defecto 10).\n\n"
        "**Salida:** `referencia{latitud, longitud}`, `radio_km`, `total` y "
        "`destinos[id_destino, nombre, municipio, distancia_km]`.\n\n"
        "Solo se consideran destinos **activos con coordenadas registradas** "
        "(HU-12). La distancia es en línea recta (haversine), en km. Los "
        "resultados se ordenan de menor a mayor distancia y se limitan a "
        "`limite`. Sin destinos dentro del radio se responde 200 con lista "
        "vacía, `success: false` y `errorCode: NO_RESULTS`.\n\n"
        "**Seguridad:** requiere un JWT válido de cualquier rol."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": DestinosCercanosResponseSchema,
            "description": "Destinos dentro del radio (puede no haber ninguno).",
            "content": {
                "application/json": {
                    "examples": {
                        "con_resultados": {
                            "summary": "Un destino a 16.7 km",
                            "value": {
                                "mensaje": "Consulta de destinos cercanos exitosa",
                                "data": {
                                    "referencia": _REFERENCIA,
                                    "radio_km": 50,
                                    "total": 1,
                                    "destinos": [
                                        {
                                            "id_destino": 15,
                                            "nombre": "Reserva Natural Demo",
                                            "municipio": "Salento",
                                            "distancia_km": 16.7,
                                        }
                                    ],
                                },
                                "success": True,
                            },
                        },
                        "sin_resultados": {
                            "summary": "Ningún destino dentro del radio",
                            "value": {
                                "mensaje": "No existen destinos dentro del radio indicado",
                                "data": {
                                    "referencia": _REFERENCIA,
                                    "radio_km": 1,
                                    "total": 0,
                                    "destinos": [],
                                },
                                "success": False,
                            },
                        },
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Falta la latitud o la longitud, o un parámetro está fuera de rango.",
            "Debe indicar la latitud y la longitud de referencia",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible consultar los destinos cercanos",
        ),
    },
)
def consultar_destinos_cercanos(
    # Se reciben como texto para responder 400 con un mensaje que nombre el
    # parámetro, en lugar del 422 genérico de FastAPI.
    latitud: str | None = Query(
        None,
        description="Obligatoria. Entre -90 y 90.",
        json_schema_extra={"type": "number", "example": 4.5339},
    ),
    longitud: str | None = Query(
        None,
        description="Obligatoria. Entre -180 y 180.",
        json_schema_extra={"type": "number", "example": -75.6811},
    ),
    radio_km: str | None = Query(
        None,
        description="Radio de búsqueda en km; mayor a 0. Por defecto 50.",
        json_schema_extra={"type": "number", "example": 50},
    ),
    limite: str | None = Query(
        None,
        description="Máximo de destinos a devolver; entero mayor a 0. Por defecto 10.",
        json_schema_extra={"type": "integer", "example": 5},
    ),
    _: dict = Depends(autenticar_jwt),
    caso: ConsultarDestinosCercanosUseCase = Depends(
        obtener_caso_consultar_destinos_cercanos
    ),
) -> DestinosCercanosResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(latitud, longitud, radio_km, limite)
    except ParametroCercaniaInvalidoError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except PersistenciaDestinosCercanosError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return DestinosCercanosResponseSchema(
        success=respuesta.success,
        message=respuesta.mensaje,
        errorCode=None if respuesta.success else "NO_RESULTS",
        data=DestinosCercanosDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
