from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.autorizacion import ROL_GUIA, requerir_rol_jwt
from app.api.dependencies.huespedes import obtener_caso_consultar_habitaciones_tour
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.habitaciones_tour import (
    ErrorHabitacionesTourResponseSchema,
    HabitacionesTourDataSchema,
    HabitacionesTourResponseSchema,
)
from app.domain.exceptions.habitaciones_tour import (
    IdentificadorTourInvalidoError,
    PersistenciaHabitacionesTourError,
    TourDelGuiaNoEncontradoError,
)
from app.services.use_cases.consultar_habitaciones_tour import ConsultarHabitacionesTourUseCase


router = APIRouter(prefix="/api/v1/alojamiento/tours", tags=["Alojamientos"])

autorizar_guia_habitaciones_jwt = requerir_rol_jwt(
    ROL_GUIA, "Solo un usuario con rol Guía puede consultar las habitaciones del tour"
)


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorHabitacionesTourResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


_EJEMPLO_HABITACIONES = [
    {
        "numero": "101",
        "tipo_habitacion": "DOBLE",
        "estado_ocupacion": "OCUPADA",
        "estado_limpieza": "LIMPIA",
        "huespedes": ["Ana Gómez", "Luis Díaz"],
    },
    {
        "numero": "102",
        "tipo_habitacion": "DOBLE",
        "estado_ocupacion": "LIBRE",
        "estado_limpieza": "EN_LIMPIEZA",
        "huespedes": [],
    },
]


@router.get(
    "/{id_tour}/habitaciones",
    response_model=HabitacionesTourResponseSchema,
    summary="Visualizar estado de habitaciones del tour",
    description=(
        "Le da al guía una vista actual del alojamiento de su grupo.\n\n"
        "**Entrada:** `id_tour` (ruta).\n\n"
        "**Salida:** `id_tour`, `id_alojamiento`, `total` y "
        "`habitaciones[numero, tipo_habitacion, estado_ocupacion, "
        "estado_limpieza, huespedes]`.\n\n"
        "`estado_ocupacion` es LIBRE u OCUPADA y `estado_limpieza` es LIMPIA, "
        "EN_LIMPIEZA o FUERA_DE_SERVICIO (HU-39). Cada consulta devuelve el "
        "estado del momento; la pantalla puede repetirla periódicamente. Si el "
        "tour aún no tiene habitaciones se responde 200 con lista vacía, "
        "`success: false` y `errorCode: NO_RESULTS`.\n\n"
        "**Seguridad:** requiere JWT con rol **Guía**; solo el guía asignado "
        "al tour puede consultarlo (404 si no)."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": HabitacionesTourResponseSchema,
            "description": "Habitaciones del tour (puede no haber ninguna asignada).",
            "content": {
                "application/json": {
                    "examples": {
                        "con_habitaciones": {
                            "summary": "Dos habitaciones del tour 801",
                            "value": {
                                "mensaje": "Consulta de habitaciones del tour exitosa",
                                "data": {"id_tour": 801, "id_alojamiento": 27, "total": 2, "habitaciones": _EJEMPLO_HABITACIONES},
                                "success": True,
                            },
                        },
                        "sin_habitaciones": {
                            "summary": "Tour sin habitaciones asignadas",
                            "value": {
                                "mensaje": "El tour no tiene habitaciones asignadas",
                                "data": {"id_tour": 802, "id_alojamiento": 27, "total": 0, "habitaciones": []},
                                "success": False,
                            },
                        },
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Identificador con formato inválido.", "El identificador del tour no es válido"
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_403_FORBIDDEN: _error_doc(
            "El rol no es Guía.", "Solo un usuario con rol Guía puede consultar las habitaciones del tour"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El tour no existe o no está asignado al guía.",
            "No existe un tour asignado al guía con el identificador indicado",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.", "No fue posible consultar las habitaciones del tour"
        ),
    },
)
def consultar_habitaciones_tour(
    # Texto para responder 400 con mensaje propio en vez del 422 genérico.
    id_tour: str = Path(
        ...,
        description="Identificador entero positivo del tour.",
        json_schema_extra={"type": "integer"},
    ),
    id_guia: int = Depends(autorizar_guia_habitaciones_jwt),
    caso: ConsultarHabitacionesTourUseCase = Depends(obtener_caso_consultar_habitaciones_tour),
) -> HabitacionesTourResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_tour, id_guia)
    except IdentificadorTourInvalidoError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except TourDelGuiaNoEncontradoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except PersistenciaHabitacionesTourError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return HabitacionesTourResponseSchema(
        success=respuesta.success,
        message=respuesta.mensaje,
        errorCode=None if respuesta.success else "NO_RESULTS",
        data=HabitacionesTourDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
