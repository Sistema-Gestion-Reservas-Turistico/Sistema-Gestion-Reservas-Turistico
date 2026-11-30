from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.autorizacion import autorizar_administrador_jwt
from app.api.dependencies.destinos import (
    obtener_caso_actualizar_destino,
    obtener_caso_registrar_destino,
)
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.gestion_destino import (
    DestinoGestionDataSchema,
    DestinoGestionResponseSchema,
    DestinoRequest,
    ErrorDestinoGestionResponseSchema,
)
from app.domain.exceptions.alojamiento import MunicipioHabilitadoNoEncontradoError
from app.domain.exceptions.destino import DestinoNoEncontradoError
from app.domain.exceptions.ficha_destino import IdentificadorDestinoInvalidoError
from app.domain.exceptions.gestion_destino import (
    DatosDestinoInvalidosError,
    DestinoDuplicadoError,
    PersistenciaDestinoError,
)
from app.domain.models.destino import (
    AvisoDestinoCreate,
    DestinoCreate,
    DestinoGestionResponse,
)
from app.services.use_cases.gestionar_destino import (
    ActualizarDestinoUseCase,
    RegistrarDestinoUseCase,
)


router = APIRouter(prefix="/api/v1/geo/destinos", tags=["Geografía"])

_DESCRIPCION_CUERPO = (
    "**Entrada:** `nombre`, `descripcion`, `id_municipio`, `tipos_turismo` "
    "(códigos de TIPO_TURISMO), `actividades` (nombres), "
    "`imagen_principal_url` (ya almacenada, TEC-09), `estado_destino` "
    "(ABIERTO | RESTRINGIDO | CERRADO; por defecto ABIERTO) y `avisos[tipo, "
    "mensaje, vigente_desde, vigente_hasta]` (opcionales). Son obligatorios "
    "`nombre`, `id_municipio` y `tipos_turismo`.\n\n"
    "**Salida:** `id_destino`, `nombre`, `id_municipio`, `tipos_turismo`, "
    "`estado_destino`, `estado_coordenadas`, `estado`.\n\n"
    "**Seguridad:** requiere JWT con rol **Administrador**."
)


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorDestinoGestionResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


def _exito_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": DestinoGestionResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {
                    "mensaje": mensaje,
                    "data": {
                        "id_destino": 15,
                        "nombre": "Reserva Natural Demo",
                        "id_municipio": 63690,
                        "tipos_turismo": ["AVENTURA", "ECOTURISMO"],
                        "estado_destino": "ABIERTO",
                        "estado_coordenadas": "PENDIENTES",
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
        "Ya hay un destino con ese nombre en el municipio.",
        "Ya existe un destino con el mismo nombre en el municipio",
    ),
}


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=DestinoGestionResponseSchema,
    summary="Registrar destino turístico",
    description=(
        "Crea un destino para que los clientes lo exploren y los paquetes se "
        "asocien a él. Queda en estado **ACTIVO** con `estado_coordenadas` "
        "**PENDIENTES**: las coordenadas se registran después en HU-12.\n\n"
        + _DESCRIPCION_CUERPO
    ),
    responses={
        status.HTTP_201_CREATED: _exito_doc(
            "Destino registrado en estado ACTIVO.", "Destino registrado exitosamente"
        ),
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Campo obligatorio faltante, tipo de turismo inválido o aviso inválido.",
            "Debe indicar al menos un tipo de turismo",
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El municipio no existe o no está habilitado.",
            "No existe un municipio habilitado con el identificador indicado",
        ),
        **_ERRORES_COMUNES,
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible registrar el destino",
        ),
    },
)
def registrar_destino(
    solicitud: DestinoRequest,
    _: None = Depends(autorizar_administrador_jwt),
    caso: RegistrarDestinoUseCase = Depends(obtener_caso_registrar_destino),
) -> DestinoGestionResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(_a_dominio(solicitud))
    except DatosDestinoInvalidosError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except MunicipioHabilitadoNoEncontradoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except DestinoDuplicadoError as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except PersistenciaDestinoError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))
    return _respuesta(respuesta)


@router.put(
    "/{id_destino}",
    response_model=DestinoGestionResponseSchema,
    summary="Editar destino turístico",
    description=(
        "Actualiza el destino con el mismo cuerpo y las mismas validaciones "
        "del registro. Conserva el `id_destino` y el `estado`, por lo que los "
        "paquetes ya creados siguen apuntando a él. Las coordenadas de HU-12 "
        "se conservan, salvo que cambie el municipio: entonces vuelven a "
        "**PENDIENTES**. Los avisos enviados reemplazan a los anteriores.\n\n"
        + _DESCRIPCION_CUERPO
    ),
    responses={
        status.HTTP_200_OK: _exito_doc(
            "Destino actualizado.", "Destino actualizado exitosamente"
        ),
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Identificador inválido, campo faltante, tipo de turismo o aviso inválido.",
            "El identificador del destino no es válido",
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El destino no existe, o el municipio no existe o no está habilitado.",
            "No existe un destino con el identificador indicado",
        ),
        **_ERRORES_COMUNES,
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible actualizar el destino",
        ),
    },
)
def actualizar_destino(
    solicitud: DestinoRequest,
    id_destino: str = Path(
        ...,
        description="Identificador entero positivo del destino.",
        json_schema_extra={"type": "integer"},
    ),
    _: None = Depends(autorizar_administrador_jwt),
    caso: ActualizarDestinoUseCase = Depends(obtener_caso_actualizar_destino),
) -> DestinoGestionResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_destino, _a_dominio(solicitud))
    except (IdentificadorDestinoInvalidoError, DatosDestinoInvalidosError) as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except (DestinoNoEncontradoError, MunicipioHabilitadoNoEncontradoError) as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except DestinoDuplicadoError as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except PersistenciaDestinoError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))
    return _respuesta(respuesta)


def _a_dominio(solicitud: DestinoRequest) -> DestinoCreate:
    datos = solicitud.model_dump(exclude={"avisos"})
    avisos = (
        [AvisoDestinoCreate(**aviso.model_dump()) for aviso in solicitud.avisos]
        if solicitud.avisos is not None
        else None
    )
    return DestinoCreate(**datos, avisos=avisos)


def _respuesta(respuesta: DestinoGestionResponse) -> DestinoGestionResponseSchema:
    return DestinoGestionResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=DestinoGestionDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
