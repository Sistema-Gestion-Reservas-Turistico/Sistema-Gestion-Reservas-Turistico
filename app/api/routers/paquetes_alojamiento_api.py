from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.autorizacion import autorizar_administrador_jwt
from app.api.dependencies.paquetes import obtener_caso_asignar_alojamiento
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.asignacion_alojamiento import (
    AsignacionAlojamientoDataSchema,
    AsignacionAlojamientoResponseSchema,
    AsignarAlojamientoRequest,
    ErrorAsignacionAlojamientoResponseSchema,
)
from app.domain.exceptions.asignacion_alojamiento import (
    AlojamientoActivoNoEncontradoError,
    ConflictoAsignacionAlojamientoError,
    DatosAsignacionInvalidosError,
    PersistenciaAsignacionError,
)
from app.domain.exceptions.paquete_turistico import (
    IdentificadorPaqueteInvalidoError,
    PaqueteNoEncontradoError,
)
from app.domain.models.asignacion_alojamiento import AsignarAlojamientoCreate
from app.services.use_cases.asignar_alojamiento_paquete import (
    AsignarAlojamientoPaqueteUseCase,
)


router = APIRouter(prefix="/api/v1/paquetes/admin", tags=["Paquetes turísticos"])

_SIN_HABITACIONES = (
    "El alojamiento no tiene habitaciones disponibles del tipo y cantidad "
    "solicitados para las fechas indicadas"
)


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorAsignacionAlojamientoResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.post(
    "/{id_paquete}/alojamiento",
    status_code=status.HTTP_201_CREATED,
    response_model=AsignacionAlojamientoResponseSchema,
    summary="Asignar alojamiento al paquete",
    description=(
        "Asegura la estadía de los viajeros con habitaciones realmente "
        "disponibles: asigna un alojamiento aliado a un paquete en "
        "**BORRADOR**.\n\n"
        "**Entrada:** `id_paquete` (en la ruta), `id_alojamiento`, "
        "`tipo_habitacion`, `cantidad_habitaciones`, `fecha_ingreso` y "
        "`fecha_salida` (en el cuerpo).\n\n"
        "**Validaciones:** el paquete existe y sigue en BORRADOR; la salida "
        "es posterior al ingreso y ambas fechas caen dentro de las del "
        "paquete; `tipo_habitacion` es un valor activo de TIPO_HABITACION; el "
        "alojamiento existe, está activo y ofrece ese tipo.\n\n"
        "**Dependencia:** antes de guardar consulta a Alojamiento con "
        "**API_INT_DispoHotel** (`GET /api/internal/alojamiento/dispo`) "
        "cuántas habitaciones del tipo están libres en esas noches. Si no "
        "alcanzan responde 409; si Alojamiento no responde, 503.\n\n"
        "**Salida:** `id_paquete`, `id_alojamiento`, `nombre_alojamiento`, "
        "`tipo_habitacion`, `cantidad_habitaciones`, `fecha_ingreso`, "
        "`fecha_salida`, `noches`, `estado_asignacion`.\n\n"
        "**Seguridad:** requiere JWT con rol **Administrador**."
    ),
    responses={
        status.HTTP_201_CREATED: {
            "model": AsignacionAlojamientoResponseSchema,
            "description": "Habitaciones asignadas (ASIGNADO).",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Alojamiento asignado al paquete exitosamente",
                        "data": {
                            "id_paquete": 301,
                            "id_alojamiento": 27,
                            "nombre_alojamiento": "Hotel Aliado Central",
                            "tipo_habitacion": "DOBLE",
                            "cantidad_habitaciones": 15,
                            "fecha_ingreso": "2027-02-05",
                            "fecha_salida": "2027-02-08",
                            "noches": 3,
                            "estado_asignacion": "ASIGNADO",
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Campo faltante o inválido, fechas fuera del paquete o tipo de habitación inactivo.",
            "Las fechas de alojamiento deben estar dentro de las fechas del paquete",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_403_FORBIDDEN: _error_doc(
            "Se requiere rol Administrador.", "Administrator access is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El paquete no existe, o el alojamiento no existe o está inactivo.",
            "No existe un alojamiento activo con el identificador indicado",
        ),
        status.HTTP_409_CONFLICT: _error_doc(
            "Sin habitaciones suficientes, paquete no editable o tipo no ofrecido.",
            _SIN_HABITACIONES,
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "Falla la base de datos o no responde Alojamiento.",
            "No fue posible asignar el alojamiento al paquete",
        ),
    },
)
def asignar_alojamiento(
    solicitud: AsignarAlojamientoRequest,
    id_paquete: str = Path(
        ...,
        description="Identificador entero positivo del paquete.",
        json_schema_extra={"type": "integer"},
    ),
    _: None = Depends(autorizar_administrador_jwt),
    caso: AsignarAlojamientoPaqueteUseCase = Depends(obtener_caso_asignar_alojamiento),
) -> AsignacionAlojamientoResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(
            id_paquete, AsignarAlojamientoCreate(**solicitud.model_dump())
        )
    except (IdentificadorPaqueteInvalidoError, DatosAsignacionInvalidosError) as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except (PaqueteNoEncontradoError, AlojamientoActivoNoEncontradoError) as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except ConflictoAsignacionAlojamientoError as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except PersistenciaAsignacionError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return AsignacionAlojamientoResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=AsignacionAlojamientoDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
