from dataclasses import asdict

from fastapi import APIRouter, Depends, status

from app.api.dependencies.autorizacion import autorizar_administrador_jwt
from app.api.dependencies.paquetes import obtener_caso_asignar_vehiculo
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.asignacion_vehiculo import (
    AsignacionVehiculoDataSchema,
    AsignacionVehiculoResponseSchema,
    AsignarVehiculoRequest,
    ErrorAsignacionVehiculoResponseSchema,
)
from app.domain.exceptions.mapa_ruta import RutaNoEncontradaError
from app.domain.exceptions.vinculo_transporte import (
    ConflictoVinculoTransporteError,
    DatosAsignacionInvalidosError,
    PaqueteNoEncontradoError,
    PersistenciaVinculoError,
    VehiculoNoEncontradoError,
)
from app.domain.models.vinculo_transporte import AsignarVehiculoCreate
from app.services.use_cases.asignar_vehiculo_paquete_ruta import (
    AsignarVehiculoPaqueteRutaUseCase,
)


router = APIRouter(prefix="/api/v1/transporte/asignaciones", tags=["Transporte"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorAsignacionVehiculoResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=AsignacionVehiculoResponseSchema,
    summary="Asignar vehículo a paquete y ruta",
    description=(
        "Garantiza que cada viaje programado tenga una unidad asignada: "
        "vincula un vehículo disponible a un paquete turístico y a su ruta.\n\n"
        "**Entrada:** `id_vehiculo`, `id_paquete` e `id_ruta` (obligatorios).\n\n"
        "**Salida:** `id_asignacion`, `id_vehiculo`, `placa`, `id_paquete`, "
        "`id_ruta`, `fecha_inicio`, `fecha_fin` (las del paquete) y `estado`.\n\n"
        "**Reglas:** el paquete debe estar en **BORRADOR**; el vehículo, "
        "**ACTIVO** y con capacidad mayor o igual al `cupo_maximo` del paquete; "
        "no se asigna dos veces el mismo vehículo al mismo paquete; y "
        "**API_INT_DispoVehiculo** debe reportarlo libre en las fechas del "
        "paquete.\n\n"
        "Comparte la regla y los datos con `POST /api/v1/paquetes/admin/"
        "{id_paquete}/transporte` (HU-47): una asignación hecha por "
        "cualquiera de los dos ocupa el vehículo para el otro.\n\n"
        "**Seguridad:** requiere JWT con rol **Administrador**."
    ),
    responses={
        status.HTTP_201_CREATED: {
            "model": AsignacionVehiculoResponseSchema,
            "description": "Vehículo asignado.",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Vehículo asignado al paquete y a la ruta exitosamente",
                        "data": {
                            "id_asignacion": 77,
                            "id_vehiculo": 18,
                            "placa": "ABC123",
                            "id_paquete": 301,
                            "id_ruta": 44,
                            "fecha_inicio": "2027-02-05",
                            "fecha_fin": "2027-02-08",
                            "estado": "ASIGNADO",
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Falta el vehículo, el paquete o la ruta, o no son enteros positivos.",
            "Debe indicar el vehículo, el paquete y la ruta",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_403_FORBIDDEN: _error_doc(
            "Se requiere rol Administrador.", "Administrator access is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El paquete, la ruta o el vehículo no existen.",
            "No existe un vehículo con el identificador indicado",
        ),
        status.HTTP_409_CONFLICT: _error_doc(
            "Vehículo ocupado, inactivo, con capacidad insuficiente, ya asignado "
            "al paquete, o paquete fuera de BORRADOR. El mensaje indica cuál.",
            "El vehículo no está disponible para las fechas del paquete",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos o API_INT_DispoVehiculo no responden.",
            "No fue posible asignar el vehículo al paquete",
        ),
    },
)
def asignar_vehiculo(
    solicitud: AsignarVehiculoRequest,
    _: None = Depends(autorizar_administrador_jwt),
    caso: AsignarVehiculoPaqueteRutaUseCase = Depends(obtener_caso_asignar_vehiculo),
) -> AsignacionVehiculoResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(AsignarVehiculoCreate(**solicitud.model_dump()))
    except DatosAsignacionInvalidosError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except (
        PaqueteNoEncontradoError,
        RutaNoEncontradaError,
        VehiculoNoEncontradoError,
    ) as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except ConflictoVinculoTransporteError as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except PersistenciaVinculoError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return AsignacionVehiculoResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=AsignacionVehiculoDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
