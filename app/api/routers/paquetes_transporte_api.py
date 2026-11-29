from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.autorizacion import autorizar_administrador_jwt
from app.api.dependencies.paquetes import obtener_caso_vincular_transporte
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.vinculo_transporte import (
    ErrorVinculoTransporteResponseSchema,
    VincularTransporteRequest,
    VinculoTransporteDataSchema,
    VinculoTransporteResponseSchema,
)
from app.domain.exceptions.mapa_ruta import RutaNoEncontradaError
from app.domain.exceptions.vinculo_transporte import (
    ConflictoVinculoTransporteError,
    DatosVinculoInvalidosError,
    IdentificadorPaqueteInvalidoError,
    PaqueteNoEncontradoError,
    PersistenciaVinculoError,
    VehiculoNoEncontradoError,
)
from app.domain.models.vinculo_transporte import VincularTransporteCreate
from app.services.use_cases.vincular_transporte_paquete import (
    VincularTransportePaqueteUseCase,
)


router = APIRouter(prefix="/api/v1/paquetes/admin", tags=["Paquetes turísticos"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorVinculoTransporteResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.post(
    "/{id_paquete}/transporte",
    status_code=status.HTTP_201_CREATED,
    response_model=VinculoTransporteResponseSchema,
    summary="Vincular transporte al paquete",
    description=(
        "Garantiza el transporte de cada viaje con una unidad disponible y "
        "suficiente: vincula una ruta y un vehículo a un paquete en "
        "**BORRADOR**.\n\n"
        "**Entrada:** `id_paquete` (en la ruta), `id_ruta` e `id_vehiculo` "
        "(en el cuerpo).\n\n"
        "**Validaciones:** el paquete existe y sigue en BORRADOR; la ruta "
        "existe (NEW-03); el vehículo está ACTIVO y su capacidad cubre el "
        "`cupo_maximo`; el vehículo no está ya en este paquete.\n\n"
        "**Dependencia:** antes de guardar consulta a Transporte con "
        "**API_INT_DispoVehiculo** (`GET /api/internal/transporte/dispo`) si "
        "el vehículo está libre entre `fecha_inicio` y `fecha_fin` del "
        "paquete. Si está ocupado responde 409; si Transporte no responde, 503.\n\n"
        "**Salida:** `id_paquete`, `id_ruta`, `id_vehiculo`, `placa`, "
        "`capacidad`, `fecha_inicio`, `fecha_fin`, `estado_vinculo`.\n\n"
        "**Seguridad:** requiere JWT con rol **Administrador**."
    ),
    responses={
        status.HTTP_201_CREATED: {
            "model": VinculoTransporteResponseSchema,
            "description": "Ruta y vehículo vinculados (ASIGNADO).",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Componente de transporte vinculado al paquete exitosamente",
                        "data": {
                            "id_paquete": 301,
                            "id_ruta": 44,
                            "id_vehiculo": 18,
                            "placa": "ABC123",
                            "capacidad": 35,
                            "fecha_inicio": "2027-02-05",
                            "fecha_fin": "2027-02-08",
                            "estado_vinculo": "ASIGNADO",
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Falta la ruta o el vehículo, o un identificador no es válido.",
            "Debe indicar la ruta y el vehículo a vincular",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_403_FORBIDDEN: _error_doc(
            "Se requiere rol Administrador.", "Administrator access is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El paquete, la ruta o el vehículo no existe.",
            "No existe un paquete con el identificador indicado",
        ),
        status.HTTP_409_CONFLICT: _error_doc(
            "Vehículo ocupado en esas fechas, paquete no editable, vehículo "
            "inactivo, capacidad insuficiente o vehículo ya vinculado.",
            "El vehículo no está disponible para las fechas del paquete",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "Falla la base de datos o no responde Transporte.",
            "No fue posible vincular el transporte al paquete",
        ),
    },
)
def vincular_transporte(
    solicitud: VincularTransporteRequest,
    id_paquete: str = Path(
        ...,
        description="Identificador entero positivo del paquete.",
        json_schema_extra={"type": "integer"},
    ),
    _: None = Depends(autorizar_administrador_jwt),
    caso: VincularTransportePaqueteUseCase = Depends(obtener_caso_vincular_transporte),
) -> VinculoTransporteResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(
            id_paquete,
            VincularTransporteCreate(
                id_ruta=solicitud.id_ruta, id_vehiculo=solicitud.id_vehiculo
            ),
        )
    except (IdentificadorPaqueteInvalidoError, DatosVinculoInvalidosError) as error:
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

    return VinculoTransporteResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=VinculoTransporteDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
