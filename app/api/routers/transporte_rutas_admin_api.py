from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.autorizacion import autorizar_administrador_jwt
from app.api.dependencies.transporte_rutas import (
    obtener_caso_actualizar_ruta,
    obtener_caso_registrar_ruta,
)
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.ruta_transporte import (
    ErrorRutaResponseSchema,
    RutaDataSchema,
    RutaRequest,
    RutaResponseSchema,
)
from app.domain.exceptions.ficha_destino import DestinoActivoNoEncontradoError
from app.domain.exceptions.mapa_ruta import (
    IdentificadorRutaInvalidoError,
    RutaNoEncontradaError,
)
from app.domain.exceptions.ruta_transporte import (
    DatosRutaInvalidosError,
    PersistenciaRutaError,
    RutaDuplicadaError,
)
from app.domain.models.ruta_transporte import ParadaCreate, RutaCreate, RutaResponse
from app.services.use_cases.gestionar_ruta_transporte import (
    ActualizarRutaUseCase,
    RegistrarRutaUseCase,
)


router = APIRouter(prefix="/api/v1/transporte/rutas", tags=["Transporte"])

_DESCRIPCION_CUERPO = (
    "**Entrada:** `nombre`, `id_destino`, `paradas[orden, nombre, "
    "tipo_parada, latitud, longitud, hora_programada, es_punto_abordaje]`. "
    "Reglas: al menos dos paradas, orden consecutivo desde 1, coordenadas "
    "válidas (latitud -90 a 90, longitud -180 a 180), al menos un punto de "
    "abordaje y `tipo_parada` activo en la categoría TIPO_PARADA.\n\n"
    "**Salida:** `id_ruta`, `nombre`, `id_destino`, `total_paradas`, "
    "`puntos_abordaje`, `estado`.\n\n"
    "**Seguridad:** requiere JWT con rol **Administrador**."
)


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorRutaResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


def _exito_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": RutaResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {
                    "mensaje": mensaje,
                    "data": {
                        "id_ruta": 44,
                        "nombre": "Armenia - Salento",
                        "id_destino": 15,
                        "total_paradas": 3,
                        "puntos_abordaje": 1,
                        "estado": "ACTIVA",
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
        "Ya hay una ruta con ese nombre para el destino.",
        "Ya existe una ruta con el mismo nombre para el destino",
    ),
}


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=RutaResponseSchema,
    summary="Registrar ruta",
    description=(
        "Crea los recorridos que luego se asignan a vehículos (HU-25) y se "
        "consultan en HU-26 a HU-30. Registra la ruta con sus paradas, tipos "
        "y puntos de abordaje en estado **ACTIVA**.\n\n" + _DESCRIPCION_CUERPO
    ),
    responses={
        status.HTTP_201_CREATED: _exito_doc(
            "Ruta registrada en estado ACTIVA.", "Ruta registrada exitosamente"
        ),
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Paradas insuficientes o inválidas, u otro campo inválido.",
            "La ruta debe tener al menos dos paradas con coordenadas válidas",
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El destino no existe o está inactivo.",
            "No existe un destino activo con el identificador indicado",
        ),
        **_ERRORES_COMUNES,
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.", "No fue posible registrar la ruta"
        ),
    },
)
def registrar_ruta(
    solicitud: RutaRequest,
    _: None = Depends(autorizar_administrador_jwt),
    caso: RegistrarRutaUseCase = Depends(obtener_caso_registrar_ruta),
) -> RutaResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(_a_dominio(solicitud))
    except DatosRutaInvalidosError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except DestinoActivoNoEncontradoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except RutaDuplicadaError as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except PersistenciaRutaError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))
    return _respuesta(respuesta)


@router.put(
    "/{id_ruta}",
    response_model=RutaResponseSchema,
    summary="Editar ruta",
    description=(
        "Actualiza la ruta con el mismo cuerpo y las mismas validaciones del "
        "registro. Conserva `id_ruta`, `estado` y el vehículo asignado, por lo "
        "que no cambia las asignaciones ya hechas (HU-25).\n\n" + _DESCRIPCION_CUERPO
    ),
    responses={
        status.HTTP_200_OK: _exito_doc("Ruta actualizada.", "Ruta actualizada exitosamente"),
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Identificador inválido, paradas insuficientes o inválidas.",
            "El identificador de la ruta no es válido",
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "La ruta no existe, o el destino no existe o está inactivo.",
            "No existe una ruta con el identificador indicado",
        ),
        **_ERRORES_COMUNES,
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.", "No fue posible actualizar la ruta"
        ),
    },
)
def actualizar_ruta(
    solicitud: RutaRequest,
    id_ruta: str = Path(
        ...,
        description="Identificador entero positivo de la ruta.",
        json_schema_extra={"type": "integer"},
    ),
    _: None = Depends(autorizar_administrador_jwt),
    caso: ActualizarRutaUseCase = Depends(obtener_caso_actualizar_ruta),
) -> RutaResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_ruta, _a_dominio(solicitud))
    except (IdentificadorRutaInvalidoError, DatosRutaInvalidosError) as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except (RutaNoEncontradaError, DestinoActivoNoEncontradoError) as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except RutaDuplicadaError as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except PersistenciaRutaError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))
    return _respuesta(respuesta)


def _a_dominio(solicitud: RutaRequest) -> RutaCreate:
    paradas = (
        [ParadaCreate(**parada.model_dump()) for parada in solicitud.paradas]
        if solicitud.paradas is not None
        else None
    )
    return RutaCreate(
        nombre=solicitud.nombre, id_destino=solicitud.id_destino, paradas=paradas
    )


def _respuesta(respuesta: RutaResponse) -> RutaResponseSchema:
    return RutaResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=RutaDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
