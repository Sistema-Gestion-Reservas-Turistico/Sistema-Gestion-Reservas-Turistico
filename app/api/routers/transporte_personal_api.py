from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.autorizacion import autorizar_administrador_jwt
from app.api.dependencies.personal_operativo import (
    obtener_caso_cambiar_estado_personal,
    obtener_caso_registrar_personal,
)
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.personal_operativo import (
    CambiarEstadoPersonalRequest,
    ErrorPersonalOperativoResponseSchema,
    PersonalOperativoDataSchema,
    PersonalOperativoResponseSchema,
    RegistrarPersonalRequest,
)
from app.domain.exceptions.personal_operativo import (
    DatosPersonalInvalidosError,
    PersistenciaPersonalError,
    PersonalConAsignacionesFuturasError,
    PersonalDuplicadoError,
    PersonalNoEncontradoError,
)
from app.domain.models.personal_operativo import PersonalOperativoResponse, RegistrarPersonalCreate
from app.services.use_cases.gestionar_personal_operativo import (
    CambiarEstadoPersonalUseCase,
    RegistrarPersonalOperativoUseCase,
)


router = APIRouter(prefix="/api/v1/transporte/personal", tags=["Transporte"])

_PERSONAL_EJEMPLO = {
    "id_personal": 55,
    "id_usuario": 2001,
    "nombre": "Carlos Rojas",
    "rol": "CONDUCTOR",
    "estado": "ACTIVO",
}


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorPersonalOperativoResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


def _exito_doc(descripcion: str, mensaje: str, personal: dict) -> dict:
    return {
        "model": PersonalOperativoResponseSchema,
        "description": descripcion,
        "content": {"application/json": {"example": {"mensaje": mensaje, "data": personal, "success": True}}},
    }


_ERROR_401 = _error_doc("Token JWT requerido o inválido.", "Authentication is required")
_ERROR_403 = _error_doc("Se requiere rol Administrador.", "Administrator access is required")


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=PersonalOperativoResponseSchema,
    summary="Registrar personal operativo (conductor o guía)",
    description=(
        "Da de alta a las personas que se asignan a vehículos (HU-22) y a "
        "tours.\n\n"
        "**Entrada:** `documento`, `nombre`, `correo`, `telefono`, `rol` "
        "(CONDUCTOR | GUIA) y `licencia_conduccion` (obligatoria para "
        "conductores).\n\n"
        "**Salida:** `id_personal`, `id_usuario`, `nombre`, `rol` y "
        "`estado`.\n\n"
        "Crea el usuario con el rol Conductor o Guía y estado **ACTIVO**. El "
        "documento y el correo no pueden estar registrados en otra cuenta "
        "(409). Pendiente de la historia: cómo recibe la persona su "
        "contraseña inicial.\n\n"
        "**Seguridad:** requiere JWT con rol **Administrador**."
    ),
    responses={
        status.HTTP_201_CREATED: _exito_doc(
            "Personal registrado.", "Personal operativo registrado exitosamente", _PERSONAL_EJEMPLO
        ),
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Datos faltantes o con formato inválido.",
            "Los conductores deben registrar la licencia de conducción",
        ),
        status.HTTP_401_UNAUTHORIZED: _ERROR_401,
        status.HTTP_403_FORBIDDEN: _ERROR_403,
        status.HTTP_409_CONFLICT: _error_doc(
            "El documento o el correo ya están registrados.",
            "Ya existe una persona con el documento o el correo indicado",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.", "No fue posible registrar al personal operativo"
        ),
    },
)
def registrar_personal(
    solicitud: RegistrarPersonalRequest,
    _: None = Depends(autorizar_administrador_jwt),
    caso: RegistrarPersonalOperativoUseCase = Depends(obtener_caso_registrar_personal),
) -> PersonalOperativoResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(RegistrarPersonalCreate(**solicitud.model_dump()))
    except Exception as error:
        return _responder_error(error)
    return _respuesta(respuesta)


@router.patch(
    "/{id_personal}/estado",
    response_model=PersonalOperativoResponseSchema,
    summary="Activar o desactivar personal operativo",
    description=(
        "Cambia el estado de un conductor o guía a **ACTIVO** o **INACTIVO**.\n\n"
        "**Entrada:** `id_personal` (ruta) y `estado`. **Salida:** el registro "
        "del personal.\n\n"
        "Una persona INACTIVO no puede asignarse a vehículos (HU-22) ni a "
        "tours. Desactivar a alguien con asignaciones que terminan hoy o "
        "después (vehículos de HU-22 o tours con huéspedes) responde 409 "
        "hasta reasignarlas.\n\n"
        "**Seguridad:** requiere JWT con rol **Administrador**."
    ),
    responses={
        status.HTTP_200_OK: _exito_doc(
            "Estado actualizado.",
            "Estado del personal operativo actualizado exitosamente",
            {**_PERSONAL_EJEMPLO, "estado": "INACTIVO"},
        ),
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Estado o identificador inválido.", "El estado debe ser ACTIVO o INACTIVO"
        ),
        status.HTTP_401_UNAUTHORIZED: _ERROR_401,
        status.HTTP_403_FORBIDDEN: _ERROR_403,
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El personal no existe.", "No existe personal operativo con el identificador indicado"
        ),
        status.HTTP_409_CONFLICT: _error_doc(
            "La persona tiene asignaciones futuras.",
            "La persona tiene asignaciones futuras (tour del paquete 301 del 2027-04-09 al 2027-04-12); "
            "reasígnelas antes de desactivarla",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible actualizar el estado del personal operativo",
        ),
    },
)
def cambiar_estado_personal(
    solicitud: CambiarEstadoPersonalRequest,
    id_personal: str = Path(
        ...,
        description="Identificador entero positivo del personal.",
        json_schema_extra={"type": "integer"},
    ),
    _: None = Depends(autorizar_administrador_jwt),
    caso: CambiarEstadoPersonalUseCase = Depends(obtener_caso_cambiar_estado_personal),
) -> PersonalOperativoResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_personal, solicitud.estado)
    except Exception as error:
        return _responder_error(error)
    return _respuesta(respuesta)


_CODIGOS = (
    (DatosPersonalInvalidosError, status.HTTP_400_BAD_REQUEST),
    (PersonalNoEncontradoError, status.HTTP_404_NOT_FOUND),
    (PersonalDuplicadoError, status.HTTP_409_CONFLICT),
    (PersonalConAsignacionesFuturasError, status.HTTP_409_CONFLICT),
    (PersistenciaPersonalError, status.HTTP_503_SERVICE_UNAVAILABLE),
)


def _responder_error(error: Exception) -> JSONResponse:
    for tipo, codigo in _CODIGOS:
        if isinstance(error, tipo):
            return api_error_response(codigo, str(error), traducir=False)
    raise error


def _respuesta(respuesta: PersonalOperativoResponse) -> PersonalOperativoResponseSchema:
    return PersonalOperativoResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=PersonalOperativoDataSchema(**asdict(respuesta.data)),
    )
