from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.autorizacion import autenticar_jwt
from app.api.dependencies.pagos import obtener_caso_resumen_cobro
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.resumen_cobro import (
    ErrorResumenCobroResponseSchema,
    ResumenCobroDataSchema,
    ResumenCobroResponseSchema,
)
from app.domain.exceptions.pagos import PrecioNoDisponibleError
from app.domain.exceptions.reserva import ReservaNoEncontradaError
from app.domain.exceptions.resumen_cobro import (
    IdentificadorReservaCobroInvalidoError,
    PersistenciaResumenCobroError,
)
from app.services.use_cases.consultar_resumen_cobro import ConsultarResumenCobroUseCase


router = APIRouter(prefix="/api/v1/reservas", tags=["Reservas"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorResumenCobroResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.get(
    "/{id_reserva}/resumen-cobro",
    response_model=ResumenCobroResponseSchema,
    summary="Consultar resumen de cobro de la reserva",
    description=(
        "Muestra al cliente cuánto va a pagar antes de confirmar.\n\n"
        "**Entrada:** `id_reserva` (ruta).\n\n"
        "**Salida:** `id_reserva`, `id_paquete`, `nombre_paquete`, "
        "`estado_reserva`, `desglose` (`costo_transporte`, "
        "`costo_alojamiento`, `costo_alimentacion`), `subtotal`, "
        "`impuestos`, `total` y `moneda`.\n\n"
        "El desglose viene de **API_INT_CosteoTotal**: el mismo cálculo de "
        "HU-50 (tarifas NEW-07 o de referencia, más el IVA). `subtotal` es la "
        "suma de los costos y `total` = subtotal + impuestos, en pesos "
        "enteros; es el mismo monto que cobra HU-58. El frontend no recalcula "
        "nada. Una reserva PAGADA se resume igual, con su estado. Si el "
        "paquete aún no tiene costos, responde 409.\n\n"
        "**Seguridad:** requiere un JWT válido; solo el dueño de la reserva."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": ResumenCobroResponseSchema,
            "description": "Resumen de cobro.",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Consulta del resumen de cobro exitosa",
                        "data": {
                            "id_reserva": 9001,
                            "id_paquete": 301,
                            "nombre_paquete": "Aventura en el Eje Cafetero",
                            "estado_reserva": "PENDIENTE_PAGO",
                            "desglose": {
                                "costo_transporte": 4500000,
                                "costo_alojamiento": 12000000,
                                "costo_alimentacion": 3000000,
                            },
                            "subtotal": 19500000,
                            "impuestos": 3705000,
                            "total": 23205000,
                            "moneda": "COP",
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "El identificador no es numérico.", "El identificador de la reserva no es válido"
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc("Token JWT requerido o inválido.", "Authentication is required"),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "La reserva no existe o es de otro cliente.",
            "No existe una reserva del cliente con el identificador indicado",
        ),
        status.HTTP_409_CONFLICT: _error_doc(
            "El paquete de la reserva aún no tiene costos definidos.",
            "El paquete de la reserva no tiene costos definidos",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.", "No fue posible consultar el resumen de cobro"
        ),
    },
)
def consultar_resumen_cobro(
    id_reserva: str = Path(
        ...,
        description="Identificador entero positivo de la reserva.",
        json_schema_extra={"type": "integer"},
    ),
    claims: dict = Depends(autenticar_jwt),
    caso: ConsultarResumenCobroUseCase = Depends(obtener_caso_resumen_cobro),
) -> ResumenCobroResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_reserva, int(claims["sub"]))
    except IdentificadorReservaCobroInvalidoError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except ReservaNoEncontradaError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except PrecioNoDisponibleError as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except PersistenciaResumenCobroError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return ResumenCobroResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=ResumenCobroDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
