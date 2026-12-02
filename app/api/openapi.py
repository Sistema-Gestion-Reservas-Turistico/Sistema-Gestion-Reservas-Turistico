"""Personalización del esquema OpenAPI (/docs) para el sobre TECH-01.

Ajusta las respuestas documentadas de cada ruta para que los ejemplos usen el
mismo formato JSON que devuelve la API (success, message, timestamp,
errorCode, data).
"""

from copy import deepcopy

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi
from fastapi.routing import APIRoute

from app.api.responses import (
    ApiErrorResponse,
    ApiResponse,
    english_error_message,
    error_code_for_message,
    utc_timestamp,
)


_RUTAS_AUTH = {
    "/api/v1/auth/login",
    "/api/v1/auth/me",
    "/api/v1/auth/sesion/mantener",
    "/api/v1/auth/logout",
}

# Rutas que documentan sus propias respuestas (sin 422 ni 500 genéricos) y
# conservan los mensajes del dominio en español, sin traducirlos.
_RUTAS_MENSAJES_DOMINIO = {
    "/api/v1/geo/destinos",
    "/api/v1/geo/destinos/cercanos",
    "/api/v1/geo/destinos/{id_destino}",
    "/api/v1/geo/destinos/{id_destino}/coordenadas",
    "/api/v1/geo/destinos/{id_destino}/avisos",
    "/api/v1/geo/destinos/{id_destino}/mapa",
    "/api/v1/geo/ubicaciones",
    "/api/v1/geo/ubicaciones/estructura",
    "/api/v1/geo/ubicaciones/autocompletar",
    "/api/v1/geo/municipios/{id_municipio}/disponibilidad",
    "/api/v1/paquetes/admin",
    "/api/v1/paquetes/admin/{id_paquete}/transporte",
    "/api/v1/paquetes/admin/{id_paquete}/alojamiento",
    "/api/v1/paquetes/admin/{id_paquete}/alimentacion",
    "/api/v1/paquetes/admin/{id_paquete}/publicar",
    "/api/v1/paquetes/admin/{id_paquete}/tarifas",
    "/api/v1/paquetes/catalogo",
    "/api/v1/paquetes/catalogo/{id_paquete}/recomendaciones",
    "/api/v1/paquetes/catalogo/{id_paquete}/distintivos",
    "/api/v1/paquetes/catalogo/categorias/{categoria}/restricciones",
    "/api/v1/transporte/rutas/{id_ruta}/mapa",
    "/api/v1/transporte/rutas/{id_ruta}/paradas",
    "/api/v1/transporte/rutas/{id_ruta}/leyenda",
    "/api/v1/transporte/rutas/{id_ruta}/progreso",
    "/api/v1/transporte/personal",
    "/api/v1/transporte/personal/{id_personal}/estado",
    "/api/v1/transporte/reservas/{id_reserva}/abordaje",
    "/api/v1/transporte/vehiculos",
    "/api/v1/transporte/vehiculos/{id_vehiculo}/estado",
    "/api/v1/transporte/vehiculos/{id_vehiculo}/conductor",
    "/api/v1/transporte/vehiculos/{id_vehiculo}/documentos",
    "/api/v1/transporte/asignaciones",
    "/api/v1/transporte/rutas",
    "/api/v1/transporte/rutas/{id_ruta}",
    "/api/v1/reservas",
    "/api/v1/reservas/{id_reserva}/metodo-pago",
    "/api/v1/reservas/{id_reserva}/resumen-cobro",
    "/api/v1/pagos/procesar",
    "/api/v1/pagos/webhook",
    "/api/v1/pagos/recibos",
    "/api/v1/pagos/{id_transaccion}/estado",
    "/api/v1/alimentacion/menu",
    "/api/v1/alimentacion/menu/especiales",
    "/api/v1/alimentacion/menu/{id_item}/disponibilidad",
    "/api/v1/alimentacion/pedidos",
    "/api/v1/alimentacion/pedidos/{id_pedido}/confirmacion",
    "/api/v1/alimentacion/pedidos/{id_pedido}/preferencias",
    "/api/v1/alojamiento/admin",
    "/api/v1/alojamiento/catalogo",
    "/api/v1/alojamiento/catalogo/{id_alojamiento}",
    "/api/v1/alojamiento/catalogo/{id_alojamiento}/servicios",
    "/api/v1/alojamiento/catalogo/{id_alojamiento}/habitaciones",
    "/api/v1/alojamiento/catalogo/{id_alojamiento}/mapa",
    "/api/v1/alojamiento/admin/{id_alojamiento}",
    "/api/v1/alojamiento/admin/ajustes",
    "/api/v1/alojamiento/huespedes/{id_huesped}/cargos",
    "/api/v1/alojamiento/huespedes/{id_huesped}/habitacion",
    "/api/v1/alojamiento/habitaciones/{id_habitacion}/estado",
    "/api/v1/alojamiento/tours/{id_tour}/habitaciones",
}

# Códigos de error cuyas respuestas conservan data (200 sin resultados, o
# 409 de HU-50 que listan los componentes o tarifas que faltan).
_ERROR_CODES_CON_DATA = {
    "SESION_INACTIVA",
    "NO_RESULTS",
    "COMPONENTES_FALTANTES",
    "TARIFAS_FALTANTES",
}


def configurar_openapi(app: FastAPI) -> None:
    """Reemplaza el generador OpenAPI por defecto de la app."""

    def generar() -> dict:
        if app.openapi_schema is None:
            app.openapi_schema = _construir_esquema(app)
        return app.openapi_schema

    app.openapi = generar


def _construir_esquema(app: FastAPI) -> dict:
    esquema = get_openapi(
        title=app.title,
        version=app.version,
        openapi_version=app.openapi_version,
        description=app.description,
        routes=app.routes,
    )
    _restaurar_nulls_en_ejemplos(app, esquema)
    _limpiar_data_en_errores_alojamiento(esquema)

    esquema["components"]["schemas"]["ApiResponse"] = (
        ApiResponse[object].model_json_schema()
    )
    esquema["components"]["schemas"]["ApiErrorResponse"] = (
        ApiErrorResponse.model_json_schema()
    )

    for ruta, path_item in esquema["paths"].items():
        for operacion in path_item.values():
            if isinstance(operacion, dict) and "responses" in operacion:
                _ajustar_operacion(ruta, operacion)
    return esquema


def _restaurar_nulls_en_ejemplos(app: FastAPI, esquema: dict) -> None:
    """Devuelve a los ejemplos los campos en null que get_openapi elimina.

    FastAPI genera el esquema con ``exclude_none=True``, así que un ejemplo
    como ``{"coordenadas": null, "url_mapa": null}`` perdería esos campos.
    Se copian los ejemplos tal como se declararon en cada ruta.
    """
    for route in _rutas_api(app.routes):
        for metodo in route.methods:
            operacion = esquema["paths"].get(route.path_format, {}).get(metodo.lower())
            if not operacion:
                continue
            for codigo, declarada in route.responses.items():
                original = declarada.get("content", {}).get("application/json", {})
                generado = (
                    operacion["responses"].get(str(codigo), {})
                    .get("content", {})
                    .get("application/json")
                )
                if generado is None:
                    continue
                if isinstance(original.get("example"), dict) and "example" in generado:
                    generado["example"] = deepcopy(original["example"])
                for nombre, ejemplo in original.get("examples", {}).items():
                    if nombre in generado.get("examples", {}) and "value" in ejemplo:
                        generado["examples"][nombre]["value"] = deepcopy(ejemplo["value"])


def _rutas_api(rutas) -> list[APIRoute]:
    """APIRoute de la app, incluidas las de cada router incluido.

    Desde FastAPI 0.16x cada ``include_router`` queda envuelto en un objeto
    con ``original_router``; las rutas de ese router ya traen su prefijo.
    """
    encontradas: list[APIRoute] = []
    for ruta in rutas:
        if isinstance(ruta, APIRoute):
            encontradas.append(ruta)
        elif hasattr(ruta, "original_router"):
            encontradas.extend(_rutas_api(ruta.original_router.routes))
    return encontradas


def _limpiar_data_en_errores_alojamiento(esquema: dict) -> None:
    """Los ejemplos 403/503 de alojamiento-alimentación deben tener data=None."""
    respuestas = (
        esquema["paths"]
        .get("/api/v1/parametros/alojamiento-alimentacion", {})
        .get("get", {})
        .get("responses", {})
    )
    for codigo in ("403", "503"):
        ejemplos = (
            respuestas.get(codigo, {})
            .get("content", {})
            .get("application/json", {})
            .get("examples", {})
        )
        for ejemplo in ejemplos.values():
            ejemplo["value"]["data"] = None


def _respuesta_error(descripcion: str, referencia: str, ejemplo: dict | None) -> dict:
    contenido: dict = {"schema": {"$ref": f"#/components/schemas/{referencia}"}}
    if ejemplo is not None:
        contenido["example"] = ejemplo
    return {"description": descripcion, "content": {"application/json": contenido}}


def _ejemplo_error(mensaje: str, error_code: str) -> dict:
    return {
        "success": False,
        "message": mensaje,
        "timestamp": utc_timestamp(),
        "errorCode": error_code,
        "data": None,
    }


def _ajustar_operacion(ruta: str, operacion: dict) -> None:
    respuestas = operacion["responses"]
    es_auth = ruta in _RUTAS_AUTH
    es_dominio = ruta in _RUTAS_MENSAJES_DOMINIO

    if es_auth:
        validacion = _respuesta_error(
            "Request validation failed", "SesionErrorResponse", None
        )
        interna = _respuesta_error("Internal server error", "SesionErrorResponse", None)
    else:
        validacion = _respuesta_error(
            "Request validation failed",
            "ApiErrorResponse",
            _ejemplo_error("Request validation failed", "VALIDATION_ERROR"),
        )
        interna = _respuesta_error(
            "Internal server error",
            "ApiErrorResponse",
            _ejemplo_error(
                "An unexpected server error occurred", "INTERNAL_SERVER_ERROR"
            ),
        )

    if es_dominio:
        respuestas.pop("422", None)
    elif ruta == "/api/v1/auth/login":
        respuestas.pop("422", None)
        respuestas["400"] = {
            **validacion,
            "description": "Email or password field is missing or invalid",
        }
        respuestas.setdefault("500", interna)
    else:
        respuestas["422"] = validacion
        respuestas.setdefault("500", interna)

    for codigo, respuesta in respuestas.items():
        status_code = int(codigo) if str(codigo).isdigit() else 500
        for media_type in respuesta.get("content", {}).values():
            if es_auth:
                media_type.pop("example", None)
                media_type.pop("examples", None)
            if isinstance(media_type.get("example"), dict):
                media_type["example"] = _envolver_ejemplo(
                    media_type["example"], status_code, traducir=not es_dominio
                )
            for ejemplo in media_type.get("examples", {}).values():
                if isinstance(ejemplo.get("value"), dict):
                    ejemplo["value"] = _envolver_ejemplo(
                        ejemplo["value"], status_code, traducir=not es_dominio
                    )


def _envolver_ejemplo(ejemplo: dict, status_code: int, traducir: bool = True) -> dict:
    """Convierte un ejemplo escrito en cualquier formato al sobre TECH-01."""
    success = bool(ejemplo.get("success", status_code < 400))
    mensaje = ejemplo.get("message", ejemplo.get("mensaje"))
    if not isinstance(mensaje, str):
        mensaje = "Request completed successfully" if success else "The request failed"
    if traducir:
        mensaje = english_error_message(mensaje, status_code)

    if success:
        error_code = None
    elif status_code < 400:
        error_code = ejemplo.get("errorCode") or "NO_RESULTS"
    else:
        error_code = ejemplo.get("errorCode") or error_code_for_message(
            mensaje, status_code
        )

    return {
        "success": success,
        "message": mensaje,
        "timestamp": utc_timestamp(),
        "errorCode": error_code,
        "data": (
            ejemplo.get("data")
            if success or error_code in _ERROR_CODES_CON_DATA
            else None
        ),
    }
