from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.autorizacion import autorizar_administrador_jwt
from app.api.dependencies.conductores import obtener_caso_asignar_conductor
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.asignacion_conductor import (
    AsignacionConductorDataSchema,
    AsignacionConductorResponseSchema,
    AsignarConductorRequest,
    ErrorAsignacionConductorResponseSchema,
)
from app.domain.exceptions.asignacion_conductor import (
    ConductorNoEncontradoError,
    ConflictoAsignacionConductorError,
    DatosAsignacionConductorInvalidosError,
    PersistenciaAsignacionConductorError,
)
from app.domain.exceptions.vinculo_transporte import VehiculoNoEncontradoError
from app.domain.models.asignacion_conductor import AsignarConductorCreate
from app.services.use_cases.asignar_conductor_vehiculo import (
    AsignarConductorVehiculoUseCase,
)


router = APIRouter(prefix="/api/v1/transporte/vehiculos", tags=["Transporte"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorAsignacionConductorResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.put(
    "/{id_vehiculo}/conductor",
    response_model=AsignacionConductorResponseSchema,
    summary="Asignar conductor al vehículo",
    description=(
        "Deja un responsable único por unidad y por período, sin dobles "
        "asignaciones.\n\n"
        "**Entrada:** `id_vehiculo` (ruta), `id_conductor`, `fecha_inicio` y "
        "`fecha_fin` (YYYY-MM-DD; obligatorios).\n\n"
        "**Salida:** `id_vehiculo`, `placa`, `id_conductor`, "
        "`nombre_conductor`, `fecha_inicio`, `fecha_fin`, `estado_asignacion`.\n\n"
        "**Reglas:** el vehículo debe existir y estar ACTIVO; el conductor, "
        "existir, estar activo y tener rol Conductor. Si el conductor ya "
        "tiene otra asignación que se cruza (ambos días incluidos) se "
        "responde 409. Asignar un nuevo conductor al **mismo vehículo y "
        "rango** reemplaza al anterior; si otro conductor tiene el vehículo "
        "solo en parte del rango, también se responde 409.\n\n"
        "**Seguridad:** requiere JWT con rol **Administrador**."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": AsignacionConductorResponseSchema,
            "description": "Conductor asignado (o reemplazado) para el rango.",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Conductor asignado al vehículo exitosamente",
                        "data": {
                            "id_vehiculo": 18,
                            "placa": "ABC123",
                            "id_conductor": 55,
                            "nombre_conductor": "Carlos Rojas",
                            "fecha_inicio": "2027-02-05",
                            "fecha_fin": "2027-02-08",
                            "estado_asignacion": "ASIGNADO",
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Falta el conductor o las fechas, o son inválidas.",
            "Debe indicar el conductor a asignar",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_403_FORBIDDEN: _error_doc(
            "Se requiere rol Administrador.", "Administrator access is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El vehículo no existe, o el conductor no existe, no está activo o no es Conductor.",
            "No existe un conductor activo con el identificador indicado",
        ),
        status.HTTP_409_CONFLICT: _error_doc(
            "Cruce de horario del conductor, vehículo inactivo u ocupado por otro conductor.",
            "Error de disponibilidad: el conductor ya tiene una asignación en esa fecha y hora",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible asignar el conductor al vehículo",
        ),
    },
)
def asignar_conductor(
    solicitud: AsignarConductorRequest,
    id_vehiculo: str = Path(
        ...,
        description="Identificador entero positivo del vehículo.",
        json_schema_extra={"type": "integer"},
    ),
    _: None = Depends(autorizar_administrador_jwt),
    caso: AsignarConductorVehiculoUseCase = Depends(obtener_caso_asignar_conductor),
) -> AsignacionConductorResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_vehiculo, AsignarConductorCreate(**solicitud.model_dump()))
    except DatosAsignacionConductorInvalidosError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except (VehiculoNoEncontradoError, ConductorNoEncontradoError) as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except ConflictoAsignacionConductorError as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except PersistenciaAsignacionConductorError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return AsignacionConductorResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=AsignacionConductorDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
