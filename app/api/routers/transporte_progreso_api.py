from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, Query, status

from app.api.dependencies.autorizacion import autenticar_jwt
from app.api.dependencies.transporte_rutas import obtener_caso_consultar_progreso
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.progreso_trayecto import (
    ErrorProgresoTrayectoResponseSchema,
    ProgresoTrayectoDataSchema,
    ProgresoTrayectoResponseSchema,
)
from app.domain.exceptions.mapa_ruta import IdentificadorRutaInvalidoError
from app.domain.exceptions.progreso_trayecto import (
    FechaProgresoInvalidaError,
    PersistenciaProgresoError,
    ViajeNoProgramadoError,
)
from app.services.use_cases.consultar_progreso_trayecto import ConsultarProgresoTrayectoUseCase


router = APIRouter(prefix="/api/v1/transporte/rutas", tags=["Transporte"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorProgresoTrayectoResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.get(
    "/{id_ruta}/progreso",
    response_model=ProgresoTrayectoResponseSchema,
    summary="Consultar progreso del trayecto",
    description=(
        "Alimenta la barra de progreso del viaje.\n\n"
        "**Entrada:** `id_ruta` (ruta) y `fecha` (query, obligatoria, "
        "YYYY-MM-DD).\n\n"
        "**Salida:** `id_ruta`, `fecha`, `hora_inicio`, `hora_fin`, "
        "`hora_consulta`, `porcentaje_avance`, `paradas_completadas`, "
        "`total_paradas` y `estado_viaje`.\n\n"
        "El avance se calcula **por hora programada** (no por GPS): "
        "(hora actual - hora de inicio) / (hora de fin - hora de inicio), "
        "limitado entre 0 y 100. `estado_viaje` es PROGRAMADO antes de la "
        "salida, EN_CURSO durante el viaje y FINALIZADO después de la "
        "llegada. Una parada cuenta como completada cuando su hora "
        "programada ya llegó. La hora actual es la de Colombia.\n\n"
        "**Seguridad:** requiere un JWT válido."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": ProgresoTrayectoResponseSchema,
            "description": "Progreso del viaje en la fecha.",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Consulta del progreso del trayecto exitosa",
                        "data": {
                            "id_ruta": 44,
                            "fecha": "2027-02-05",
                            "hora_inicio": "07:00",
                            "hora_fin": "09:30",
                            "hora_consulta": "08:15",
                            "porcentaje_avance": 50.0,
                            "paradas_completadas": 2,
                            "total_paradas": 3,
                            "estado_viaje": "EN_CURSO",
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Fecha ausente o con formato inválido, o id de ruta inválido.",
            "La fecha debe tener el formato YYYY-MM-DD",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "La ruta no existe o no tiene viaje en la fecha.",
            "No existe un viaje programado para la ruta y la fecha indicadas",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible consultar el progreso del trayecto",
        ),
    },
)
def consultar_progreso(
    id_ruta: str = Path(
        ...,
        description="Identificador entero positivo de la ruta.",
        json_schema_extra={"type": "integer"},
    ),
    fecha: str | None = Query(
        default=None,
        description="Obligatoria. Fecha del viaje en formato YYYY-MM-DD.",
        examples=["2027-02-05"],
    ),
    _: dict = Depends(autenticar_jwt),
    caso: ConsultarProgresoTrayectoUseCase = Depends(obtener_caso_consultar_progreso),
) -> ProgresoTrayectoResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_ruta, fecha)
    except (IdentificadorRutaInvalidoError, FechaProgresoInvalidaError) as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except ViajeNoProgramadoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except PersistenciaProgresoError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return ProgresoTrayectoResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=ProgresoTrayectoDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
