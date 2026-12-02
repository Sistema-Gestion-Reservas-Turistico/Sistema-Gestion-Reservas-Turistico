from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.autorizacion import requerir_conductor_jwt
from app.api.dependencies.transporte_rutas import obtener_caso_registrar_documento
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.documento_vehiculo import (
    DocumentoVehiculoDataSchema,
    DocumentoVehiculoResponseSchema,
    ErrorDocumentoVehiculoResponseSchema,
    RegistrarDocumentoRequest,
)
from app.domain.exceptions.documento_vehiculo import (
    DatosDocumentoInvalidosError,
    DocumentoVigenteDuplicadoError,
    PersistenciaDocumentoError,
    VehiculoDelConductorNoEncontradoError,
)
from app.domain.models.documento_vehiculo import RegistrarDocumentoCreate
from app.services.use_cases.registrar_documento_vehiculo import RegistrarDocumentoVehiculoUseCase


router = APIRouter(prefix="/api/v1/transporte/vehiculos", tags=["Transporte"])

autorizar_conductor_documentos_jwt = requerir_conductor_jwt(
    "Solo un usuario con rol Conductor puede registrar documentos del vehículo"
)


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorDocumentoVehiculoResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.post(
    "/{id_vehiculo}/documentos",
    status_code=status.HTTP_201_CREATED,
    response_model=DocumentoVehiculoResponseSchema,
    summary="Registrar documento del vehículo",
    description=(
        "Mantiene al día la documentación legal y mecánica de cada unidad.\n\n"
        "**Entrada:** `id_vehiculo` (ruta), `tipo_documento` (SOAT | "
        "REVISION_TECNICOMECANICA | SEGURO), `numero_documento`, "
        "`fecha_expedicion` (opcional), `fecha_vencimiento` y `archivo_url` "
        "(soporte almacenado, TEC-09).\n\n"
        "**Salida:** `id_documento`, `id_vehiculo`, `tipo_documento`, "
        "`numero_documento`, `fecha_vencimiento`, `estado_documento` y "
        "`dias_para_vencer` (calculados con la fecha de hoy en Colombia).\n\n"
        "**Reglas:** el vehículo debe ser del conductor autenticado (404 si "
        "no). El vencimiento no puede ser anterior a hoy ni a la expedición. "
        "No puede haber dos documentos del mismo tipo en estado VIGENTE "
        "(409); uno POR_VENCER sí admite registrar la renovación. Un "
        "vehículo con el SOAT o la revisión técnico-mecánica vencidos no se "
        "ofrece como disponible (API_INT_DispoVehiculo). Una tarea "
        "programada avisa por correo al conductor cuando a un documento le "
        "quedan 30 días o menos.\n\n"
        "**Seguridad:** requiere JWT con rol **Conductor**."
    ),
    responses={
        status.HTTP_201_CREATED: {
            "model": DocumentoVehiculoResponseSchema,
            "description": "Documento registrado con su estado calculado.",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Documento del vehículo registrado exitosamente",
                        "data": {
                            "id_documento": 9,
                            "id_vehiculo": 18,
                            "tipo_documento": "SOAT",
                            "numero_documento": "SOAT-2026-4471",
                            "fecha_vencimiento": "2027-03-15",
                            "estado_documento": "VIGENTE",
                            "dias_para_vencer": 141,
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Tipo inválido, fechas inválidas o datos faltantes.",
            "La fecha de vencimiento no puede ser anterior a la fecha actual",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_403_FORBIDDEN: _error_doc(
            "El rol no es Conductor.",
            "Solo un usuario con rol Conductor puede registrar documentos del vehículo",
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El vehículo no existe o no es del conductor.",
            "No existe un vehículo del conductor con el identificador indicado",
        ),
        status.HTTP_409_CONFLICT: _error_doc(
            "Ya hay un documento VIGENTE del mismo tipo.",
            "Ya existe un documento vigente de este tipo para el vehículo",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible registrar el documento del vehículo",
        ),
    },
)
def registrar_documento(
    solicitud: RegistrarDocumentoRequest,
    id_vehiculo: str = Path(
        ...,
        description="Identificador entero positivo del vehículo.",
        json_schema_extra={"type": "integer"},
    ),
    id_conductor: int = Depends(autorizar_conductor_documentos_jwt),
    caso: RegistrarDocumentoVehiculoUseCase = Depends(obtener_caso_registrar_documento),
) -> DocumentoVehiculoResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_vehiculo, id_conductor, RegistrarDocumentoCreate(**solicitud.model_dump()))
    except DatosDocumentoInvalidosError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except VehiculoDelConductorNoEncontradoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except DocumentoVigenteDuplicadoError as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except PersistenciaDocumentoError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return DocumentoVehiculoResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=DocumentoVehiculoDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
