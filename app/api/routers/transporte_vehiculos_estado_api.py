from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.autorizacion import autorizar_conductor_vehiculo_jwt
from app.api.dependencies.estado_vehiculo import obtener_caso_actualizar_estado_vehiculo
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.estado_vehiculo import (
    CambiarEstadoVehiculoRequest,
    ErrorEstadoVehiculoResponseSchema,
    EstadoVehiculoDataSchema,
    EstadoVehiculoResponseSchema,
)
from app.domain.exceptions.estado_vehiculo import (
    DatosEstadoVehiculoInvalidosError,
    PersistenciaEstadoVehiculoError,
    VehiculoAjenoError,
    VehiculoConViajesProgramadosError,
)
from app.domain.exceptions.vinculo_transporte import VehiculoNoEncontradoError
from app.domain.models.estado_vehiculo import CambiarEstadoVehiculoCreate
from app.services.use_cases.actualizar_estado_vehiculo import (
    ActualizarEstadoVehiculoUseCase,
)


router = APIRouter(prefix="/api/v1/transporte/vehiculos", tags=["Transporte"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorEstadoVehiculoResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


def _exito(mensaje: str, estado: str, motivo: str) -> dict:
    return {
        "mensaje": mensaje,
        "data": {
            "id_vehiculo": 18,
            "placa": "ABC123",
            "estado": estado,
            "motivo": motivo,
            "fecha_actualizacion": "2026-10-25T14:30:00-05:00",
        },
        "success": True,
    }


@router.patch(
    "/{id_vehiculo}/estado",
    response_model=EstadoVehiculoResponseSchema,
    summary="Cambiar estado operativo del vehículo",
    description=(
        "Refleja si la unidad puede o no tomar nuevos viajes: el conductor "
        "activa o inactiva **su propio** vehículo.\n\n"
        "**Entrada:** `id_vehiculo` (ruta), `estado` (ACTIVO | INACTIVO) y "
        "`motivo` (opcional).\n\n"
        "**Salida:** `id_vehiculo`, `placa`, `estado`, `motivo`, "
        "`fecha_actualizacion` (ISO 8601, hora de Colombia).\n\n"
        "**Reglas:** solo el conductor asignado al vehículo puede cambiarlo "
        "(403). No se puede inactivar un vehículo con viajes programados, es "
        "decir, asignaciones a paquetes (HU-25 / HU-47) que aún no terminan "
        "(409). Un vehículo INACTIVO deja de aparecer disponible en "
        "API_INT_DispoVehiculo y no se puede asignar a paquetes. Si ya está "
        "en el estado pedido se responde 200 sin cambios.\n\n"
        "**Seguridad:** requiere JWT con rol **Conductor**."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": EstadoVehiculoResponseSchema,
            "description": "Estado actualizado, o sin cambios si ya estaba en ese estado.",
            "content": {
                "application/json": {
                    "examples": {
                        "actualizado": {
                            "summary": "Vehículo inactivado por mantenimiento",
                            "value": _exito(
                                "Estado del vehículo actualizado exitosamente",
                                "INACTIVO",
                                "Mantenimiento preventivo",
                            ),
                        },
                        "sin_cambios": {
                            "summary": "Ya estaba en el estado solicitado",
                            "value": _exito(
                                "El vehículo ya se encontraba en el estado solicitado (sin cambios)",
                                "INACTIVO",
                                "Mantenimiento preventivo",
                            ),
                        },
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Estado distinto de ACTIVO o INACTIVO, motivo o identificador inválidos.",
            "El estado debe ser ACTIVO o INACTIVO",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_403_FORBIDDEN: _error_doc(
            "El rol no es Conductor o el vehículo es de otro conductor.",
            "El vehículo no está asignado al conductor autenticado",
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El vehículo no existe.",
            "No existe un vehículo con el identificador indicado",
        ),
        status.HTTP_409_CONFLICT: _error_doc(
            "El vehículo tiene viajes programados.",
            "El vehículo tiene viajes programados y no puede inactivarse",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible actualizar el estado del vehículo",
        ),
    },
)
def cambiar_estado_vehiculo(
    solicitud: CambiarEstadoVehiculoRequest,
    id_vehiculo: str = Path(
        ...,
        description="Identificador entero positivo del vehículo.",
        json_schema_extra={"type": "integer"},
    ),
    id_conductor: int = Depends(autorizar_conductor_vehiculo_jwt),
    caso: ActualizarEstadoVehiculoUseCase = Depends(
        obtener_caso_actualizar_estado_vehiculo
    ),
) -> EstadoVehiculoResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(
            id_vehiculo,
            id_conductor,
            CambiarEstadoVehiculoCreate(estado=solicitud.estado, motivo=solicitud.motivo),
        )
    except DatosEstadoVehiculoInvalidosError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except VehiculoAjenoError as error:
        return _error(status.HTTP_403_FORBIDDEN, str(error))
    except VehiculoNoEncontradoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except VehiculoConViajesProgramadosError as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except PersistenciaEstadoVehiculoError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return EstadoVehiculoResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=EstadoVehiculoDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
