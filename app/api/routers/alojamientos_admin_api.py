from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.alojamientos import (
    obtener_caso_actualizar_alojamiento,
    obtener_caso_registrar_alojamiento,
)
from app.api.dependencies.autorizacion import autorizar_administrador_jwt
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.alojamiento import (
    AlojamientoDataSchema,
    AlojamientoRequest,
    AlojamientoResponseSchema,
    ErrorAlojamientoResponseSchema,
)
from app.domain.exceptions.alojamiento import (
    AlojamientoDuplicadoError,
    AlojamientoNoEncontradoError,
    DatosAlojamientoInvalidosError,
    IdentificadorAlojamientoInvalidoError,
    MunicipioHabilitadoNoEncontradoError,
    PersistenciaAlojamientoError,
)
from app.domain.models.alojamiento import (
    AlojamientoCreate,
    AlojamientoResponse,
    HabitacionCreate,
)
from app.services.use_cases.gestionar_alojamiento import (
    ActualizarAlojamientoUseCase,
    RegistrarAlojamientoUseCase,
)


router = APIRouter(prefix="/api/v1/alojamiento/admin", tags=["Alojamientos"])

_DESCRIPCION_CUERPO = (
    "**Entrada:** `nombre`, `descripcion`, `direccion`, `id_municipio`, "
    "`latitud`, `longitud`, `servicios`, `habitaciones[tipo_habitacion, "
    "cantidad, capacidad_personas, precio_noche]`, `imagenes` (URLs ya "
    "almacenadas, TEC-09). Son obligatorios `nombre`, `direccion`, "
    "`id_municipio` y `habitaciones`.\n\n"
    "**Salida:** `id_alojamiento`, `nombre`, `id_municipio`, "
    "`total_habitaciones` (suma de las cantidades), `tipos_habitacion`, "
    "`estado`.\n\n"
    "**Seguridad:** requiere JWT con rol **Administrador**."
)


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorAlojamientoResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


def _exito_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": AlojamientoResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {
                    "mensaje": mensaje,
                    "data": {
                        "id_alojamiento": 27,
                        "nombre": "Hotel Aliado Central",
                        "id_municipio": 63001,
                        "total_habitaciones": 40,
                        "tipos_habitacion": ["SENCILLA", "DOBLE", "TRIPLE"],
                        "estado": "ACTIVO",
                    },
                    "success": True,
                }
            }
        },
    }


_ERRORES_COMUNES = {
    status.HTTP_401_UNAUTHORIZED: _error_doc(
        "Token JWT requerido o inválido.", "Authentication is required"
    ),
    status.HTTP_403_FORBIDDEN: _error_doc(
        "Se requiere rol Administrador.", "Administrator access is required"
    ),
    status.HTTP_409_CONFLICT: _error_doc(
        "Ya hay un alojamiento con ese nombre en el municipio.",
        "Ya existe un alojamiento con el mismo nombre en el municipio",
    ),
}


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=AlojamientoResponseSchema,
    summary="Registrar alojamiento",
    description=(
        "Pobla el catálogo de hoteles que consultan los clientes y que asignan "
        "los paquetes (HU-48). Registra el alojamiento con sus habitaciones, "
        "servicios y fotos en estado **ACTIVO**.\n\n" + _DESCRIPCION_CUERPO
    ),
    responses={
        status.HTTP_201_CREATED: _exito_doc(
            "Alojamiento registrado en estado ACTIVO.",
            "Alojamiento registrado exitosamente",
        ),
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Campo obligatorio faltante, habitaciones o tipos inválidos.",
            "El alojamiento debe tener al menos un tipo de habitación con cantidad mayor a 0",
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El municipio no existe o no está habilitado.",
            "No existe un municipio habilitado con el identificador indicado",
        ),
        **_ERRORES_COMUNES,
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible registrar el alojamiento",
        ),
    },
)
def registrar_alojamiento(
    solicitud: AlojamientoRequest,
    _: None = Depends(autorizar_administrador_jwt),
    caso: RegistrarAlojamientoUseCase = Depends(obtener_caso_registrar_alojamiento),
) -> AlojamientoResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(_a_dominio(solicitud))
    except DatosAlojamientoInvalidosError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except MunicipioHabilitadoNoEncontradoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except AlojamientoDuplicadoError as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except PersistenciaAlojamientoError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))
    return _respuesta(respuesta)


@router.put(
    "/{id_alojamiento}",
    response_model=AlojamientoResponseSchema,
    summary="Editar alojamiento",
    description=(
        "Actualiza los datos de un alojamiento con el mismo cuerpo y las "
        "mismas validaciones del registro. Conserva el `id_alojamiento` y el "
        "`estado`, por lo que no rompe las asignaciones de paquetes "
        "existentes.\n\n" + _DESCRIPCION_CUERPO
    ),
    responses={
        status.HTTP_200_OK: _exito_doc(
            "Alojamiento actualizado.", "Alojamiento actualizado exitosamente"
        ),
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Identificador inválido, campo faltante, habitaciones o tipos inválidos.",
            "El identificador del alojamiento no es válido",
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El alojamiento no existe, o el municipio no existe o no está habilitado.",
            "No existe un alojamiento con el identificador indicado",
        ),
        **_ERRORES_COMUNES,
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible actualizar el alojamiento",
        ),
    },
)
def actualizar_alojamiento(
    solicitud: AlojamientoRequest,
    id_alojamiento: str = Path(
        ...,
        description="Identificador entero positivo del alojamiento.",
        json_schema_extra={"type": "integer"},
    ),
    _: None = Depends(autorizar_administrador_jwt),
    caso: ActualizarAlojamientoUseCase = Depends(obtener_caso_actualizar_alojamiento),
) -> AlojamientoResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_alojamiento, _a_dominio(solicitud))
    except (IdentificadorAlojamientoInvalidoError, DatosAlojamientoInvalidosError) as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except (AlojamientoNoEncontradoError, MunicipioHabilitadoNoEncontradoError) as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except AlojamientoDuplicadoError as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except PersistenciaAlojamientoError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))
    return _respuesta(respuesta)


def _a_dominio(solicitud: AlojamientoRequest) -> AlojamientoCreate:
    datos = solicitud.model_dump(exclude={"habitaciones"})
    habitaciones = (
        [HabitacionCreate(**h.model_dump()) for h in solicitud.habitaciones]
        if solicitud.habitaciones is not None
        else None
    )
    return AlojamientoCreate(**datos, habitaciones=habitaciones)


def _respuesta(respuesta: AlojamientoResponse) -> AlojamientoResponseSchema:
    return AlojamientoResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=AlojamientoDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
