from dataclasses import asdict

from fastapi import APIRouter, Depends, status

from app.api.dependencies.alimentacion import obtener_caso_programar_menu_especial
from app.api.dependencies.autorizacion import autorizar_administrador_jwt
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.menu_especial import (
    ErrorMenuEspecialResponseSchema,
    MenuEspecialDataSchema,
    MenuEspecialResponseSchema,
    ProgramarMenuEspecialRequest,
)
from app.domain.exceptions.menu_especial import (
    DatosMenuEspecialInvalidosError,
    PersistenciaMenuEspecialError,
    RestauranteActivoNoEncontradoError,
    VigenciaCruzadaError,
)
from app.domain.models.menu_especial import ProgramarMenuEspecialCreate
from app.services.use_cases.programar_menu_especial import ProgramarMenuEspecialUseCase


router = APIRouter(prefix="/api/v1/alimentacion", tags=["Alimentación"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorMenuEspecialResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.post(
    "/menu/especiales",
    status_code=status.HTTP_201_CREATED,
    response_model=MenuEspecialResponseSchema,
    summary="Programar menú especial con precios por temporada",
    description=(
        "Permite promociones y precios de temporada que se activan y "
        "desactivan solos.\n\n"
        "**Entrada:** `id_restaurante`, `nombre`, `fecha_inicio` y "
        "`fecha_fin` (YYYY-MM-DD) e `items[id_item, precio_especial]`.\n\n"
        "**Salida:** `id_menu_especial`, `id_restaurante`, `nombre`, "
        "`fecha_inicio`, `fecha_fin`, `total_items` y `estado`.\n\n"
        "**Reglas:** el restaurante debe estar activo (404) y los ítems ser "
        "de su carta. `fecha_inicio` no puede ser anterior a hoy ni "
        "`fecha_fin` anterior a `fecha_inicio`; cada `precio_especial` debe "
        "ser mayor a 0. Un ítem no puede tener dos precios especiales con "
        "vigencias cruzadas (409). El menú queda **PROGRAMADO** (VIGENTE si "
        "empieza hoy) y una tarea programada (TEC-08) lo pasa a VIGENTE y "
        "VENCIDO según las fechas. Mientras está vigente, la carta "
        "(GET /api/v1/alimentacion/menu) muestra el precio especial; al "
        "vencer vuelve al regular.\n\n"
        "**Seguridad:** requiere JWT con rol **Administrador**."
    ),
    responses={
        status.HTTP_201_CREATED: {
            "model": MenuEspecialResponseSchema,
            "description": "Menú especial programado.",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Menú especial programado exitosamente",
                        "data": {
                            "id_menu_especial": 87,
                            "id_restaurante": 12,
                            "nombre": "Menú de temporada alta",
                            "fecha_inicio": "2026-12-15",
                            "fecha_fin": "2027-01-10",
                            "total_items": 2,
                            "estado": "PROGRAMADO",
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Fechas, precios o ítems inválidos.",
            "La fecha de fin no puede ser anterior a la fecha de inicio",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_403_FORBIDDEN: _error_doc(
            "Se requiere rol Administrador.", "Administrator access is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El restaurante no existe o está inactivo.",
            "No existe un restaurante aliado activo con el identificador indicado",
        ),
        status.HTTP_409_CONFLICT: _error_doc(
            "Un ítem ya tiene un precio especial con fechas cruzadas.",
            "El ítem 1024 ya tiene un precio especial con vigencia cruzada en el menú especial 86",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible programar el menú especial",
        ),
    },
)
def programar_menu_especial(
    solicitud: ProgramarMenuEspecialRequest,
    _: None = Depends(autorizar_administrador_jwt),
    caso: ProgramarMenuEspecialUseCase = Depends(obtener_caso_programar_menu_especial),
) -> MenuEspecialResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(ProgramarMenuEspecialCreate(**solicitud.model_dump()))
    except DatosMenuEspecialInvalidosError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except RestauranteActivoNoEncontradoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except VigenciaCruzadaError as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except PersistenciaMenuEspecialError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return MenuEspecialResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=MenuEspecialDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
