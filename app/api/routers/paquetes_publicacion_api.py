from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.autorizacion import autorizar_administrador_jwt
from app.api.dependencies.paquetes import obtener_caso_publicar_paquete
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.publicacion_paquete import (
    DesgloseCostosSchema,
    ErrorPublicacionPaqueteResponseSchema,
    PublicacionPaqueteDataSchema,
    PublicacionPaqueteResponseSchema,
)
from app.domain.entities.paquete_turistico import ESTADO_BORRADOR
from app.domain.exceptions.paquete_turistico import (
    IdentificadorPaqueteInvalidoError,
    PaqueteNoEncontradoError,
)
from app.domain.exceptions.publicacion_paquete import (
    ComponentesFaltantesError,
    PaqueteYaPublicadoError,
    PersistenciaPublicacionError,
    TarifasFaltantesError,
)
from app.services.use_cases.publicar_paquete import PublicarPaqueteUseCase


router = APIRouter(prefix="/api/v1/paquetes/admin", tags=["Paquetes turísticos"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorPublicacionPaqueteResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.post(
    "/{id_paquete}/publicar",
    response_model=PublicacionPaqueteResponseSchema,
    summary="Calcular costos y publicar paquete",
    description=(
        "Fija el precio correcto del paquete y lo habilita en el catálogo de "
        "clientes (HU-51).\n\n"
        "**Entrada:** `id_paquete` (en la ruta). No lleva cuerpo.\n\n"
        "**Validaciones:** el paquete existe y sigue en BORRADOR; tiene "
        "transporte (HU-47) y alojamiento (HU-48) vinculados — la "
        "alimentación (HU-49) es opcional y cuenta 0 —; todos los "
        "componentes tienen tarifa.\n\n"
        "**Costeo:** con las tarifas vigentes al publicar (NEW-07): "
        "transporte = tarifa diaria del vehículo x días del paquete; "
        "alojamiento = `precio_noche` (NEW-02) x habitaciones x noches. "
        "`subtotal` es la suma de los componentes, `impuestos` = subtotal x "
        "tasa (19 % por defecto, `TASA_IMPUESTO_PAQUETES`) y `total` = "
        "subtotal + impuestos, la misma lógica de API_INT_CosteoTotal.\n\n"
        "**Salida:** `id_paquete`, `estado`, `desglose{costo_transporte, "
        "costo_alojamiento, costo_alimentacion}`, `subtotal`, `impuestos`, "
        "`total`.\n\n"
        "**Seguridad:** requiere JWT con rol **Administrador**."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": PublicacionPaqueteResponseSchema,
            "description": "Paquete PUBLICADO con su precio total.",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Paquete publicado exitosamente",
                        "data": {
                            "id_paquete": 301,
                            "estado": "PUBLICADO",
                            "desglose": {
                                "costo_transporte": 4500000,
                                "costo_alojamiento": 12000000,
                                "costo_alimentacion": 3000000,
                            },
                            "subtotal": 19500000,
                            "impuestos": 3705000,
                            "total": 23205000,
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "El identificador del paquete no es válido.",
            "El identificador del paquete no es válido",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_403_FORBIDDEN: _error_doc(
            "Se requiere rol Administrador.", "Administrator access is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El paquete no existe.", "No existe un paquete con el identificador indicado"
        ),
        status.HTTP_409_CONFLICT: {
            "model": ErrorPublicacionPaqueteResponseSchema,
            "description": (
                "Faltan componentes obligatorios (errorCode COMPONENTES_FALTANTES), "
                "faltan tarifas (TARIFAS_FALTANTES, con componentes_sin_tarifa) "
                "o el paquete ya está publicado (CONFLICT)."
            ),
            "content": {
                "application/json": {
                    "examples": {
                        "componentes_faltantes": {
                            "summary": "Falta el alojamiento",
                            "value": {
                                "message": "El paquete no puede publicarse: faltan componentes obligatorios",
                                "errorCode": "COMPONENTES_FALTANTES",
                                "data": {
                                    "id_paquete": 301,
                                    "estado": "BORRADOR",
                                    "componentes_faltantes": ["ALOJAMIENTO"],
                                },
                                "success": False,
                            },
                        },
                        "tarifas_faltantes": {
                            "summary": "El vehículo no tiene tarifa",
                            "value": {
                                "message": "El paquete no puede publicarse: faltan tarifas de componentes",
                                "errorCode": "TARIFAS_FALTANTES",
                                "data": {
                                    "id_paquete": 301,
                                    "estado": "BORRADOR",
                                    "componentes_sin_tarifa": ["TRANSPORTE"],
                                },
                                "success": False,
                            },
                        },
                        "ya_publicado": {
                            "summary": "El paquete ya está publicado",
                            "value": {
                                "message": "El paquete ya está publicado",
                                "errorCode": "CONFLICT",
                                "data": None,
                                "success": False,
                            },
                        },
                    }
                }
            },
        },
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible calcular los costos y publicar el paquete",
        ),
    },
)
def publicar_paquete(
    id_paquete: str = Path(
        ...,
        description="Identificador entero positivo del paquete.",
        json_schema_extra={"type": "integer"},
    ),
    _: None = Depends(autorizar_administrador_jwt),
    caso: PublicarPaqueteUseCase = Depends(obtener_caso_publicar_paquete),
) -> PublicacionPaqueteResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_paquete)
    except IdentificadorPaqueteInvalidoError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except PaqueteNoEncontradoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except PaqueteYaPublicadoError as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except ComponentesFaltantesError as error:
        return _error(
            status.HTTP_409_CONFLICT,
            str(error),
            "COMPONENTES_FALTANTES",
            {
                "id_paquete": int(id_paquete),
                "estado": ESTADO_BORRADOR,
                "componentes_faltantes": error.faltantes,
            },
        )
    except TarifasFaltantesError as error:
        return _error(
            status.HTTP_409_CONFLICT,
            str(error),
            "TARIFAS_FALTANTES",
            {
                "id_paquete": int(id_paquete),
                "estado": ESTADO_BORRADOR,
                "componentes_sin_tarifa": error.componentes,
            },
        )
    except PersistenciaPublicacionError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    costeo = respuesta.costeo
    return PublicacionPaqueteResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=PublicacionPaqueteDataSchema(
            id_paquete=respuesta.id_paquete,
            estado=respuesta.estado,
            desglose=DesgloseCostosSchema(
                costo_transporte=float(costeo.costo_transporte),
                costo_alojamiento=float(costeo.costo_alojamiento),
                costo_alimentacion=float(costeo.costo_alimentacion),
            ),
            subtotal=float(costeo.subtotal),
            impuestos=float(costeo.impuestos),
            total=float(costeo.total),
        ),
    )


def _error(
    status_code: int, mensaje: str, error_code: str | None = None, data: dict | None = None
) -> JSONResponse:
    return api_error_response(status_code, mensaje, error_code, data, traducir=False)
