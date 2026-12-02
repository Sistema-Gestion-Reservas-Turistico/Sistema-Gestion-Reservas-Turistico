from dataclasses import asdict

from fastapi import APIRouter, Depends, status

from app.api.dependencies.ajustes_alojamiento import obtener_caso_registrar_ajuste
from app.api.dependencies.autorizacion import autorizar_administrador_jwt
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.ajuste_alojamiento import (
    AjusteAlojamientoDataSchema,
    AjusteAlojamientoResponseSchema,
    ErrorAjusteAlojamientoResponseSchema,
    RegistrarAjusteRequest,
)
from app.domain.exceptions.ajuste_alojamiento import (
    ConflictoAjusteError,
    DatosAjusteInvalidosError,
    PaqueteSinAlojamientoError,
    PersistenciaAjusteError,
)
from app.domain.exceptions.asignacion_alojamiento import AlojamientoActivoNoEncontradoError
from app.domain.models.ajuste_alojamiento import RegistrarAjusteCreate
from app.services.use_cases.registrar_ajuste_alojamiento import RegistrarAjusteAlojamientoUseCase


router = APIRouter(prefix="/api/v1/alojamiento/admin", tags=["Alojamientos"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorAjusteAlojamientoResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.post(
    "/ajustes",
    status_code=status.HTTP_201_CREATED,
    response_model=AjusteAlojamientoResponseSchema,
    summary="Ajustar alojamiento del paquete",
    description=(
        "Mantiene coherente el hospedaje del grupo cuando cambia durante la "
        "operación.\n\n"
        "**Entrada:** `id_paquete`, `tipo_ajuste` (CAMBIO | TRASLADO | "
        "CANCELACION), `id_alojamiento_nuevo` (obligatorio salvo en "
        "CANCELACION) y `motivo`.\n\n"
        "**Salida:** `id_ajuste`, `id_paquete`, `tipo_ajuste`, "
        "`id_alojamiento_anterior`, `id_alojamiento_nuevo`, "
        "`estado_asignacion`.\n\n"
        "**Reglas:** el paquete debe tener un alojamiento asignado (HU-48). "
        "En CAMBIO y TRASLADO se consulta **API_INT_DispoHotel** en el "
        "alojamiento nuevo para las fechas y habitaciones del grupo (409 si "
        "no alcanza) y la asignación pasa al nuevo alojamiento como "
        "AJUSTADA. La CANCELACION libera las habitaciones y deja la "
        "asignación CANCELADA. Cada ajuste queda registrado con motivo y "
        "fecha.\n\n"
        "**Seguridad:** requiere JWT con rol **Administrador**."
    ),
    responses={
        status.HTTP_201_CREATED: {
            "model": AjusteAlojamientoResponseSchema,
            "description": "Ajuste registrado.",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Ajuste de alojamiento registrado exitosamente",
                        "data": {
                            "id_ajuste": 12,
                            "id_paquete": 301,
                            "tipo_ajuste": "CAMBIO",
                            "id_alojamiento_anterior": 27,
                            "id_alojamiento_nuevo": 31,
                            "estado_asignacion": "AJUSTADA",
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Datos faltantes o inválidos.",
            "Para un cambio o traslado debe indicar el nuevo alojamiento",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_403_FORBIDDEN: _error_doc(
            "Se requiere rol Administrador.", "Administrator access is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El paquete no tiene alojamiento asignado, o el alojamiento nuevo no existe o está inactivo.",
            "El paquete no tiene un alojamiento asignado",
        ),
        status.HTTP_409_CONFLICT: _error_doc(
            "El alojamiento nuevo no tiene habitaciones suficientes para el grupo.",
            "El alojamiento nuevo no tiene habitaciones disponibles para las fechas del grupo",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos o API_INT_DispoHotel no responden.",
            "No fue posible registrar el ajuste de alojamiento",
        ),
    },
)
def registrar_ajuste(
    solicitud: RegistrarAjusteRequest,
    _: None = Depends(autorizar_administrador_jwt),
    caso: RegistrarAjusteAlojamientoUseCase = Depends(obtener_caso_registrar_ajuste),
) -> AjusteAlojamientoResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(RegistrarAjusteCreate(**solicitud.model_dump()))
    except DatosAjusteInvalidosError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except (PaqueteSinAlojamientoError, AlojamientoActivoNoEncontradoError) as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except ConflictoAjusteError as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except PersistenciaAjusteError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return AjusteAlojamientoResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=AjusteAlojamientoDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
