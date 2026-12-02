from dataclasses import asdict

from fastapi import APIRouter, Body, Depends, Path, status

from app.api.dependencies.autorizacion import autorizar_administrador_jwt
from app.api.dependencies.huespedes import obtener_caso_actualizar_estado_habitacion
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.estado_habitacion import (
    ActualizarEstadoHabitacionRequest,
    ErrorEstadoHabitacionResponseSchema,
    EstadoHabitacionDataSchema,
    EstadoHabitacionResponseSchema,
)
from app.domain.exceptions.estado_habitacion import (
    DatosEstadoHabitacionInvalidosError,
    HabitacionNoEncontradaError,
    HabitacionOcupadaFueraDeServicioError,
    PersistenciaEstadoHabitacionError,
)
from app.services.use_cases.actualizar_estado_habitacion import ActualizarEstadoHabitacionUseCase


router = APIRouter(prefix="/api/v1/alojamiento/habitaciones", tags=["Alojamientos"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorEstadoHabitacionResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.patch(
    "/{id_habitacion}/estado",
    response_model=EstadoHabitacionResponseSchema,
    summary="Actualizar estado de limpieza de la habitación",
    description=(
        "Permite saber en todo momento qué habitaciones están listas.\n\n"
        "**Entrada:** `id_habitacion` (ruta) y `estado_limpieza` (LIMPIA | "
        "EN_LIMPIEZA | FUERA_DE_SERVICIO).\n\n"
        "**Salida:** `id_habitacion`, `numero`, `estado_limpieza`, "
        "`disponible_para_huespedes` y `fecha_actualizacion`.\n\n"
        "Solo una habitación **LIMPIA y sin huéspedes** queda disponible "
        "para recibirlos (y como destino de un traslado, HU-38). Una "
        "habitación ocupada no puede pasar a FUERA_DE_SERVICIO (409). Si ya "
        "tiene el estado pedido se responde 200 sin cambios.\n\n"
        "**Seguridad:** requiere JWT con rol **Administrador**."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": EstadoHabitacionResponseSchema,
            "description": "Estado actualizado (o sin cambios si ya lo tenía).",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Estado de la habitación actualizado exitosamente",
                        "data": {
                            "id_habitacion": 101,
                            "numero": "101",
                            "estado_limpieza": "EN_LIMPIEZA",
                            "disponible_para_huespedes": False,
                            "fecha_actualizacion": "2027-02-06T11:00:00-05:00",
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Estado faltante o inválido.", "El estado debe ser LIMPIA, EN_LIMPIEZA o FUERA_DE_SERVICIO"
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_403_FORBIDDEN: _error_doc(
            "Se requiere rol Administrador.", "Administrator access is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "La habitación no existe.", "No existe una habitación con el identificador indicado"
        ),
        status.HTTP_409_CONFLICT: _error_doc(
            "La habitación está ocupada.", "Una habitación ocupada no puede pasar a FUERA_DE_SERVICIO"
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible actualizar el estado de la habitación",
        ),
    },
)
def actualizar_estado_habitacion(
    id_habitacion: str = Path(
        ...,
        description="Identificador entero positivo de la habitación.",
        json_schema_extra={"type": "integer"},
    ),
    _: None = Depends(autorizar_administrador_jwt),
    caso: ActualizarEstadoHabitacionUseCase = Depends(obtener_caso_actualizar_estado_habitacion),
    # Opcional: sin cuerpo también responde "Debe indicar el estado de limpieza".
    solicitud: ActualizarEstadoHabitacionRequest | None = Body(default=None),
) -> EstadoHabitacionResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_habitacion, solicitud.estado_limpieza if solicitud else None)
    except DatosEstadoHabitacionInvalidosError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except HabitacionNoEncontradaError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except HabitacionOcupadaFueraDeServicioError as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except PersistenciaEstadoHabitacionError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return EstadoHabitacionResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=EstadoHabitacionDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
