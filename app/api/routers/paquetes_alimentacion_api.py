from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.alimentacion import obtener_caso_asociar_alimentacion
from app.api.dependencies.autorizacion import autorizar_administrador_jwt
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.alimentacion_paquete import (
    AlimentacionPaqueteDataSchema,
    AlimentacionPaqueteResponseSchema,
    AsociarAlimentacionRequest,
    ErrorAlimentacionPaqueteResponseSchema,
)
from app.domain.exceptions.alimentacion_paquete import (
    ConflictoAlimentacionError,
    DatosAlimentacionInvalidosError,
    PersistenciaAlimentacionError,
    RestauranteNoEncontradoError,
)
from app.domain.exceptions.paquete_turistico import (
    IdentificadorPaqueteInvalidoError,
    PaqueteNoEncontradoError,
)
from app.domain.models.alimentacion_paquete import AsociarAlimentacionCreate
from app.services.use_cases.asociar_alimentacion_paquete import (
    AsociarAlimentacionPaqueteUseCase,
)


router = APIRouter(prefix="/api/v1/paquetes/admin", tags=["Paquetes turísticos"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorAlimentacionPaqueteResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.post(
    "/{id_paquete}/alimentacion",
    status_code=status.HTTP_201_CREATED,
    response_model=AlimentacionPaqueteResponseSchema,
    summary="Asociar plan de alimentación al paquete",
    description=(
        "Incluye las comidas en la oferta del viaje con la certeza de que el "
        "restaurante puede atenderlas.\n\n"
        "**Entrada:** `id_paquete` (ruta), `id_restaurante`, "
        "`tipo_alimentacion` (código de TIPO_ALIMENTACION) y `dias` "
        "(opcional; por defecto, la duración del paquete).\n\n"
        "**Salida:** `id_paquete`, `id_restaurante`, `nombre_restaurante`, "
        "`tipo_alimentacion`, `dias`, `estado_asignacion`.\n\n"
        "**Reglas:** el paquete debe estar en **BORRADOR**; el restaurante, "
        "activo; el tipo, activo en parámetros; `dias` entre 1 y la duración "
        "del paquete. Se consulta **API_INT_ValidaMenu** (GET "
        "/api/internal/alimentacion/dispo): sin ítems DISPONIBLES del tipo "
        "pedido se responde 409. El plan es opcional y reemplaza al anterior. "
        "Con plan, NEW-07 exige `costo_alimentacion`.\n\n"
        "**Seguridad:** requiere JWT con rol **Administrador**."
    ),
    responses={
        status.HTTP_201_CREATED: {
            "model": AlimentacionPaqueteResponseSchema,
            "description": "Plan asociado (o reemplazado).",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Plan de alimentación asociado al paquete exitosamente",
                        "data": {
                            "id_paquete": 301,
                            "id_restaurante": 12,
                            "nombre_restaurante": "Restaurante Aliado Central",
                            "tipo_alimentacion": "DESAYUNO",
                            "dias": 4,
                            "estado_asignacion": "ASIGNADO",
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Días fuera de rango, tipo inexistente o datos faltantes.",
            "Los días del plan de alimentación no pueden superar la duración del paquete",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_403_FORBIDDEN: _error_doc(
            "Se requiere rol Administrador.", "Administrator access is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El paquete no existe, o el restaurante no existe o está inactivo.",
            "No existe un restaurante activo con el identificador indicado",
        ),
        status.HTTP_409_CONFLICT: _error_doc(
            "Paquete fuera de BORRADOR o restaurante sin menú disponible.",
            "El restaurante no tiene menú disponible para el tipo de alimentación solicitado",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos o Alimentación (API_INT_ValidaMenu) no responden.",
            "No fue posible incluir el plan de alimentación en el paquete",
        ),
    },
)
def asociar_alimentacion(
    solicitud: AsociarAlimentacionRequest,
    id_paquete: str = Path(
        ...,
        description="Identificador entero positivo del paquete.",
        json_schema_extra={"type": "integer"},
    ),
    _: None = Depends(autorizar_administrador_jwt),
    caso: AsociarAlimentacionPaqueteUseCase = Depends(obtener_caso_asociar_alimentacion),
) -> AlimentacionPaqueteResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_paquete, AsociarAlimentacionCreate(**solicitud.model_dump()))
    except (IdentificadorPaqueteInvalidoError, DatosAlimentacionInvalidosError) as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except (PaqueteNoEncontradoError, RestauranteNoEncontradoError) as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except ConflictoAlimentacionError as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except PersistenciaAlimentacionError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return AlimentacionPaqueteResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=AlimentacionPaqueteDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
