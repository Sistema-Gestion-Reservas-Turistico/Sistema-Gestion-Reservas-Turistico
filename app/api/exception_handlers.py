"""Traducción de excepciones a respuestas HTTP.

El dominio define qué salió mal (``app/domain/exceptions``); este módulo
decide cómo se responde por HTTP.
"""

from collections.abc import Callable

from fastapi import FastAPI
from fastapi.exceptions import HTTPException, RequestValidationError
from fastapi.requests import Request

from app.api.dependencies.autorizacion import AccesoDenegadoError
from app.api.responses import JSONResponse, api_error_response
from app.domain.exceptions.sesion import (
    PersistenciaSesionError,
    SesionCerradaPorInactividadError,
    SesionInvalidaOCerradaError,
)


_MENSAJES_HTTP = {
    400: "The request is invalid",
    401: "Authentication is required",
    403: "Administrator access is required",
    404: "The requested resource was not found",
    409: "The request conflicts with the current resource state",
    410: "The requested resource has expired",
    422: "Request validation failed",
    423: "The account is temporarily locked",
    429: "Too many requests. Try again later",
    503: "The service is temporarily unavailable",
}


def registrar_manejadores_errores(app: FastAPI) -> None:
    """Registra en la app todos los manejadores de excepciones."""
    app.add_exception_handler(HTTPException, manejar_error_http)
    app.add_exception_handler(
        SesionCerradaPorInactividadError, manejar_sesion_inactiva
    )
    app.add_exception_handler(SesionInvalidaOCerradaError, manejar_sesion_invalida)
    app.add_exception_handler(PersistenciaSesionError, manejar_persistencia_sesion)
    app.add_exception_handler(RequestValidationError, manejar_error_validacion)
    app.add_exception_handler(Exception, manejar_error_interno)


async def manejar_error_http(_: Request, error: HTTPException) -> JSONResponse:
    if isinstance(error, AccesoDenegadoError):
        return api_error_response(403, str(error.detail), traducir=False)
    mensaje = _MENSAJES_HTTP.get(error.status_code, "The request failed")
    return api_error_response(error.status_code, mensaje)


async def manejar_sesion_inactiva(
    _: Request, error: SesionCerradaPorInactividadError
) -> JSONResponse:
    return api_error_response(401, str(error), error.codigo, {"code": error.codigo})


async def manejar_sesion_invalida(
    _: Request, error: SesionInvalidaOCerradaError
) -> JSONResponse:
    return api_error_response(401, str(error), "UNAUTHORIZED")


async def manejar_persistencia_sesion(
    _: Request, error: PersistenciaSesionError
) -> JSONResponse:
    return api_error_response(503, str(error), "SERVICE_UNAVAILABLE")


async def manejar_error_interno(_: Request, __: Exception) -> JSONResponse:
    return api_error_response(
        500, "An unexpected server error occurred", "INTERNAL_SERVER_ERROR"
    )


# ── Errores de validación (RequestValidationError) ─────────────────────────
#
# Cada módulo tiene mensajes de validación propios. En lugar de una cadena de
# ``if`` en un solo manejador, cada módulo tiene su función y se elige con
# ``_VALIDADORES_POR_RUTA``. Para agregar un módulo nuevo basta con escribir
# su función y añadir una entrada a la lista.

Errores = list[dict]
ConstructorRespuesta = Callable[[Request, Errores], JSONResponse]


def _validacion_login(_: Request, errores: Errores) -> JSONResponse:
    campos = {str(item.get("loc", ("",))[-1]) for item in errores}
    if "email" in campos or "correo" in campos:
        mensaje = "The email field is required"
    elif "password" in campos:
        mensaje = "The password field is required"
    else:
        mensaje = "The login data is invalid"
    return api_error_response(400, mensaje, "VALIDATION_ERROR")


def _validacion_municipios(_: Request, __: Errores) -> JSONResponse:
    return api_error_response(
        400,
        "El campo habilitado es obligatorio y debe ser verdadero o falso",
        "VALIDATION_ERROR",
        traducir=False,
    )


def _validacion_destinos(_: Request, errores: Errores) -> JSONResponse:
    campo = next(
        (
            str(item["loc"][-1])
            for item in errores
            if item.get("loc") and item["loc"][-1] in {"latitud", "longitud"}
        ),
        "latitud",
    )
    mensaje = (
        "La latitud debe estar entre -90 y 90"
        if campo == "latitud"
        else "La longitud debe estar entre -180 y 180"
    )
    return api_error_response(400, mensaje, "VALIDATION_ERROR", traducir=False)


def _validacion_registro(_: Request, __: Errores) -> JSONResponse:
    return api_error_response(400, "Registration data is invalid", "VALIDATION_ERROR")


def _hay_error(errores: Errores, campo: str, tipo: str | None = None) -> bool:
    return any(
        campo in item.get("loc", ()) and (tipo is None or item.get("type") == tipo)
        for item in errores
    )


def _validacion_valores_categoria(request: Request, errores: Errores) -> JSONResponse:
    if request.method == "PATCH":
        mensaje = "The active field must be a boolean"
    elif request.method == "PUT" and _hay_error(errores, "codigo", "extra_forbidden"):
        mensaje = "A value code cannot be changed"
    elif _hay_error(errores, "codigo", "missing"):
        mensaje = "The code field is required"
    elif _hay_error(errores, "nombre", "missing"):
        mensaje = "The name field is required"
    elif _hay_error(errores, "nombre"):
        mensaje = "The name is required and must not exceed 100 characters"
    elif _hay_error(errores, "orden"):
        mensaje = "The order must be an integer"
    else:
        mensaje = "The value data is invalid"
    return api_error_response(400, mensaje, "VALIDATION_ERROR")


def _validacion_categorias(request: Request, errores: Errores) -> JSONResponse:
    if "/valores" in request.url.path:
        return _validacion_valores_categoria(request, errores)

    if request.method == "PUT" and _hay_error(errores, "clave", "extra_forbidden"):
        mensaje = "A category key cannot be changed"
    elif _hay_error(errores, "clave", "missing"):
        mensaje = "The key field is required"
    elif _hay_error(errores, "clave", "string_too_long"):
        mensaje = "The key must not exceed 50 characters"
    elif _hay_error(errores, "clave"):
        mensaje = "The key can contain only uppercase letters, numbers, and underscores"
    elif _hay_error(errores, "nombre"):
        mensaje = "The name is required and must not exceed 100 characters"
    else:
        mensaje = "The key and name fields are required"
    return api_error_response(400, mensaje, "VALIDATION_ERROR")


_MENSAJES_TIPO_PAQUETE = {
    "id_destino": "El identificador del destino debe ser un entero positivo",
    "cupo_maximo": "El cupo máximo debe ser un entero mayor a 0",
    "fecha_inicio": "La fecha de inicio debe tener el formato YYYY-MM-DD",
    "fecha_fin": "La fecha de fin debe tener el formato YYYY-MM-DD",
    "nombre": "El nombre del paquete debe ser texto",
    "descripcion": "La descripción debe ser texto",
    "categoria": "La categoría debe ser texto",
    "nivel_exigencia": "El nivel de exigencia debe ser texto",
    "condiciones": "Las condiciones deben ser texto",
    # Plan de alimentación (HU-49).
    "id_restaurante": "El identificador del restaurante debe ser un entero positivo",
    "tipo_alimentacion": "El tipo de alimentación debe ser texto",
    "dias": "Los días del plan de alimentación deben ser un entero mayor a 0",
    # Tarifas del paquete (NEW-07).
    "costo_transporte": "Los costos deben ser números mayores o iguales a 0",
    "costo_alojamiento": "Los costos deben ser números mayores o iguales a 0",
    "costo_alimentacion": "Los costos deben ser números mayores o iguales a 0",
    "moneda": "La moneda debe ser COP",
    # Recomendaciones (HU-53), opcionales al estructurar el paquete.
    "recomendaciones": "Las recomendaciones deben ser una lista de objetos con tipo y descripcion",
    "tipo": "El tipo de recomendación debe ser texto",
    # Vínculo de transporte (HU-47).
    "id_ruta": "Los identificadores de la ruta y del vehículo deben ser enteros positivos",
    "id_vehiculo": "Los identificadores de la ruta y del vehículo deben ser enteros positivos",
    # Asignación de alojamiento (HU-48).
    "id_alojamiento": "El identificador del alojamiento debe ser un entero positivo",
    "tipo_habitacion": "El tipo de habitación debe ser texto",
    "cantidad_habitaciones": "La cantidad de habitaciones debe ser un entero mayor a 0",
    "fecha_ingreso": "La fecha de ingreso debe tener el formato YYYY-MM-DD",
    "fecha_salida": "La fecha de salida debe tener el formato YYYY-MM-DD",
}


_MENSAJES_TIPO_VEHICULO = {
    "placa": "La placa debe ser texto con el formato AAA123",
    "marca": "La marca debe ser texto",
    "modelo_anio": "El año del modelo debe ser un número entero",
    "capacidad": "La capacidad debe ser un número entero mayor a 0",
    "tipo_vehiculo": "El tipo de vehículo debe ser texto",
}


_MENSAJES_TIPO_ALOJAMIENTO = {
    "nombre": "El nombre del alojamiento debe ser texto",
    "descripcion": "La descripción debe ser texto",
    "direccion": "La dirección debe ser texto",
    "id_municipio": "El identificador del municipio debe ser un entero positivo",
    "latitud": "La latitud debe ser un número entre -90 y 90",
    "longitud": "La longitud debe ser un número entre -180 y 180",
    "servicios": "Los servicios deben ser una lista de códigos de texto",
    "imagenes": "Las imágenes deben ser una lista de URLs",
    "habitaciones": (
        "Las habitaciones deben ser una lista de objetos con tipo_habitacion, "
        "cantidad, capacidad_personas y precio_noche"
    ),
    "tipo_habitacion": "El tipo de habitación debe ser texto",
    "cantidad": "La cantidad de habitaciones debe ser un entero mayor a 0",
    "capacidad_personas": "La capacidad de personas debe ser un entero mayor a 0",
    "precio_noche": "El precio por noche debe ser un número mayor a 0",
    # Ajustes del alojamiento del paquete (HU-40).
    "id_paquete": "El identificador del paquete debe ser un entero positivo",
    "tipo_ajuste": "El tipo de ajuste debe ser CAMBIO, TRASLADO o CANCELACION",
    "id_alojamiento_nuevo": "El identificador del alojamiento nuevo debe ser un entero positivo",
    "motivo": "El motivo debe ser texto",
}


_MENSAJES_TIPO_ESTADO_VEHICULO = {
    "estado": "El estado debe ser ACTIVO o INACTIVO",
    "motivo": "El motivo debe ser texto",
}


def _es_ruta_estado_vehiculo(ruta: str) -> bool:
    """PATCH /api/v1/transporte/vehiculos/{id_vehiculo}/estado (HU-23)."""
    return ruta.startswith("/api/v1/transporte/vehiculos/") and ruta.rstrip("/").endswith("/estado")


_MENSAJES_TIPO_CONDUCTOR = {
    "id_conductor": "El identificador del conductor debe ser un entero positivo",
    "fecha_inicio": "La fecha de inicio debe tener el formato YYYY-MM-DD",
    "fecha_fin": "La fecha de fin debe tener el formato YYYY-MM-DD",
}


def _es_ruta_conductor_vehiculo(ruta: str) -> bool:
    """PUT /api/v1/transporte/vehiculos/{id_vehiculo}/conductor (HU-22)."""
    return ruta.startswith("/api/v1/transporte/vehiculos/") and ruta.rstrip("/").endswith("/conductor")


_MENSAJES_TIPO_MENU_ESPECIAL = {
    "id_restaurante": "El identificador del restaurante debe ser un entero positivo",
    "nombre": "El nombre del menú especial debe ser texto",
    "fecha_inicio": "La fecha_inicio debe tener el formato YYYY-MM-DD",
    "fecha_fin": "La fecha_fin debe tener el formato YYYY-MM-DD",
    "items": "Los items deben ser una lista de objetos con id_item y precio_especial",
    "id_item": "El id_item de cada ítem debe ser un entero positivo",
    "precio_especial": "El precio especial de cada ítem debe ser un número mayor a 0",
}


_MENSAJES_TIPO_ESTADO_HABITACION = {
    "estado_limpieza": "El estado debe ser LIMPIA, EN_LIMPIEZA o FUERA_DE_SERVICIO",
}


_MENSAJES_TIPO_PERSONAL = {
    "documento": "El documento debe tener entre 5 y 15 dígitos",
    "nombre": "El nombre debe ser texto",
    "correo": "El correo no tiene un formato válido",
    "telefono": "El teléfono debe tener entre 7 y 15 dígitos",
    "rol": "El rol debe ser CONDUCTOR o GUIA",
    "licencia_conduccion": "La licencia de conducción debe ser texto",
    "estado": "El estado debe ser ACTIVO o INACTIVO",
}


_MENSAJES_TIPO_PAGO = {
    "id_reserva": "El identificador de la reserva debe ser un entero positivo",
    "token_pago": "El token de pago no tiene un formato válido",
}


_MENSAJES_TIPO_RESERVA = {
    "id_paquete": "El identificador del paquete debe ser un entero positivo",
    "num_viajeros": "El número de viajeros debe ser un entero mayor a 0",
    "pasajeros": "Debe registrar los datos de cada pasajero",
    "documento": "El documento de cada pasajero debe ser texto",
    "nombre": "El nombre de cada pasajero debe ser texto",
    "fecha_nacimiento": "La fecha_nacimiento de cada pasajero debe tener el formato YYYY-MM-DD",
}


_MENSAJES_TIPO_ITEM_CARTA = {
    "id_restaurante": "El identificador del restaurante debe ser un entero positivo",
    "tipo_item": "El tipo de ítem debe ser PLATILLO, BEBIDA o COMBO",
    "nombre": "El nombre del ítem debe ser texto",
    "descripcion": "La descripción debe ser texto",
    "precio": "El precio debe ser un número mayor a 0",
    "ingredientes": "Los ingredientes deben ser una lista de textos",
    "ingredientes_adicionales": "Los ingredientes adicionales deben ser una lista de textos",
    "contiene_alergenos": "El campo contiene_alergenos debe ser verdadero o falso",
    "alergenos": "Los alérgenos deben ser una lista de textos",
    "etiquetas_dieta": "Las etiquetas de dieta deben ser una lista de códigos",
    "componentes": "Los componentes deben ser una lista de identificadores de ítems",
    "imagen_url": "La URL de la imagen debe ser texto",
    "orden": "El orden debe ser un entero mayor a 0",
}


_MENSAJES_TIPO_DISPONIBILIDAD_ITEM = {
    "disponible": "El campo disponible es obligatorio y debe ser verdadero o falso",
    "motivo": "El motivo debe ser texto",
}


_MENSAJES_TIPO_PEDIDO = {
    "id_restaurante": "El identificador del restaurante debe ser un entero positivo",
    "items": "Los items deben ser una lista de objetos con id_item y cantidad",
    "id_item": "El id_item de cada ítem debe ser un entero positivo",
    "cantidad": "La cantidad de cada ítem debe ser un entero mayor a 0",
    "id_reserva": "El identificador de la reserva debe ser un entero positivo",
    # Preferencias del pedido (HU-42).
    "ingredientes_excluidos": "El campo ingredientes_excluidos debe ser una lista de textos",
    "ingredientes_agregados": "El campo ingredientes_agregados debe ser una lista de textos",
    "alergias": "El campo alergias debe ser una lista de textos",
}


_MENSAJES_TIPO_CARGO_HUESPED = {
    "concepto": "El concepto del cargo debe ser texto",
    "monto": "El monto debe ser un número mayor a 0",
    # Traslado de habitación (HU-38).
    "id_habitacion_destino": "El identificador de la habitación de destino debe ser un entero positivo",
    "motivo": "El motivo del traslado debe ser texto",
}


_MENSAJES_TIPO_DOCUMENTO_VEHICULO = {
    "tipo_documento": "El tipo de documento debe ser SOAT, REVISION_TECNICOMECANICA o SEGURO",
    "numero_documento": "El número del documento debe ser texto",
    "fecha_expedicion": "La fecha_expedicion debe tener el formato YYYY-MM-DD",
    "fecha_vencimiento": "La fecha_vencimiento debe tener el formato YYYY-MM-DD",
    "archivo_url": "El archivo_url debe ser una URL http o https válida",
}


_MENSAJES_TIPO_METODO_PAGO = {
    "metodo_pago": "El método de pago debe ser un código de texto",
}


_MENSAJES_TIPO_ASIGNACION = {
    campo: (
        "Los identificadores del vehículo, el paquete y la ruta deben ser "
        "enteros positivos"
    )
    for campo in ("id_vehiculo", "id_paquete", "id_ruta")
}


_MENSAJES_TIPO_RUTA = {
    "nombre": "El nombre debe ser texto",
    "id_destino": "El identificador del destino debe ser un entero positivo",
    "paradas": (
        "Las paradas deben ser una lista de objetos con orden, nombre, "
        "tipo_parada, latitud, longitud, hora_programada y es_punto_abordaje"
    ),
    "orden": "El orden de las paradas debe ser consecutivo empezando en 1",
    "tipo_parada": "El tipo de parada debe ser texto",
    "latitud": "La latitud de cada parada debe estar entre -90 y 90",
    "longitud": "La longitud de cada parada debe estar entre -180 y 180",
    "hora_programada": "La hora programada debe tener el formato HH:MM (24 horas)",
    "es_punto_abordaje": "El campo es_punto_abordaje debe ser verdadero o falso",
}


_MENSAJES_TIPO_DESTINO = {
    "nombre": "El nombre del destino debe ser texto",
    "descripcion": "La descripción debe ser texto",
    "id_municipio": "El identificador del municipio debe ser un entero positivo",
    "tipos_turismo": "Los tipos de turismo deben ser una lista de códigos de texto",
    "actividades": "Las actividades deben ser una lista de nombres de texto",
    "imagen_principal_url": "La imagen principal debe ser una URL de texto",
    "estado_destino": "El estado del destino debe ser ABIERTO, RESTRINGIDO o CERRADO",
    "avisos": (
        "Los avisos deben ser una lista de objetos con tipo, mensaje, "
        "vigente_desde y vigente_hasta"
    ),
    "tipo": "El tipo del aviso debe ser texto",
    "mensaje": "El mensaje del aviso debe ser texto",
    "vigente_desde": "La fecha vigente_desde del aviso debe tener el formato YYYY-MM-DD",
    "vigente_hasta": "La fecha vigente_hasta del aviso debe tener el formato YYYY-MM-DD",
}


def _es_ruta_gestion_destino(ruta: str) -> bool:
    """POST /api/v1/geo/destinos y PUT /api/v1/geo/destinos/{id_destino} (NEW-01)."""
    partes = ruta.rstrip("/").split("/")
    return partes[:5] == ["", "api", "v1", "geo", "destinos"] and len(partes) <= 6


def _validacion_por_campo(mensajes: dict[str, str]) -> ConstructorRespuesta:
    """400 en español con el mensaje del primer campo con tipo inválido.

    Los campos faltantes los valida el caso de uso; aquí solo llegan los
    errores de tipo (p. ej. capacidad="treinta") o un cuerpo que no es JSON.
    """

    def construir(_: Request, errores: Errores) -> JSONResponse:
        mensaje = "El cuerpo de la solicitud no es un JSON válido"
        for item in errores:
            # loc = ("body", "habitaciones", 0, "cantidad"): gana el campo
            # conocido más interno (aquí "cantidad").
            loc = item.get("loc", ())[1:]
            campo = next((str(p) for p in reversed(loc) if str(p) in mensajes), None)
            if campo is not None:
                mensaje = mensajes[campo]
                break
        return api_error_response(400, mensaje, "VALIDATION_ERROR", traducir=False)

    return construir


def _validacion_generica(_: Request, __: Errores) -> JSONResponse:
    return api_error_response(422, "Request validation failed", "VALIDATION_ERROR")


# (condición sobre la ruta, constructor). Gana la primera que coincida.
_VALIDADORES_POR_RUTA: list[tuple[Callable[[str], bool], ConstructorRespuesta]] = [
    (lambda ruta: ruta == "/api/v1/auth/login", _validacion_login),
    (lambda ruta: ruta.startswith("/api/v1/geo/municipios/"), _validacion_municipios),
    # Antes que la regla de coordenadas: misma raíz, otras rutas.
    (_es_ruta_gestion_destino, _validacion_por_campo(_MENSAJES_TIPO_DESTINO)),
    (lambda ruta: ruta.startswith("/api/v1/geo/destinos/"), _validacion_destinos),
    (lambda ruta: ruta == "/api/v1/usuarios/registro", _validacion_registro),
    (
        lambda ruta: ruta.startswith("/api/v1/parametros/categorias"),
        _validacion_categorias,
    ),
    (
        lambda ruta: ruta.startswith("/api/v1/paquetes/admin"),
        _validacion_por_campo(_MENSAJES_TIPO_PAQUETE),
    ),
    (
        lambda ruta: ruta == "/api/v1/transporte/vehiculos",
        _validacion_por_campo(_MENSAJES_TIPO_VEHICULO),
    ),
    (
        lambda ruta: ruta.startswith("/api/v1/reservas/") and ruta.endswith("/metodo-pago"),
        _validacion_por_campo(_MENSAJES_TIPO_METODO_PAGO),
    ),
    (
        lambda ruta: ruta.startswith("/api/v1/transporte/vehiculos/") and ruta.rstrip("/").endswith("/documentos"),
        _validacion_por_campo(_MENSAJES_TIPO_DOCUMENTO_VEHICULO),
    ),
    (_es_ruta_conductor_vehiculo, _validacion_por_campo(_MENSAJES_TIPO_CONDUCTOR)),
    (
        lambda ruta: ruta.startswith("/api/v1/alojamiento/habitaciones/"),
        _validacion_por_campo(_MENSAJES_TIPO_ESTADO_HABITACION),
    ),
    (
        lambda ruta: ruta.startswith("/api/v1/transporte/personal"),
        _validacion_por_campo(_MENSAJES_TIPO_PERSONAL),
    ),
    (
        lambda ruta: ruta.startswith("/api/v1/pagos/"),
        _validacion_por_campo(_MENSAJES_TIPO_PAGO),
    ),
    (
        lambda ruta: ruta.rstrip("/") == "/api/v1/reservas",
        _validacion_por_campo(_MENSAJES_TIPO_RESERVA),
    ),
    (
        lambda ruta: ruta.startswith("/api/v1/alimentacion/pedidos"),
        _validacion_por_campo(_MENSAJES_TIPO_PEDIDO),
    ),
    (
        lambda ruta: ruta.startswith("/api/v1/alimentacion/menu/") and ruta.rstrip("/").endswith("/disponibilidad"),
        _validacion_por_campo(_MENSAJES_TIPO_DISPONIBILIDAD_ITEM),
    ),
    (
        lambda ruta: ruta.rstrip("/") == "/api/v1/alimentacion/menu",
        _validacion_por_campo(_MENSAJES_TIPO_ITEM_CARTA),
    ),
    (
        lambda ruta: ruta.rstrip("/") == "/api/v1/alimentacion/menu/especiales",
        _validacion_por_campo(_MENSAJES_TIPO_MENU_ESPECIAL),
    ),
    (_es_ruta_estado_vehiculo, _validacion_por_campo(_MENSAJES_TIPO_ESTADO_VEHICULO)),
    (
        lambda ruta: ruta == "/api/v1/transporte/asignaciones",
        _validacion_por_campo(_MENSAJES_TIPO_ASIGNACION),
    ),
    (
        lambda ruta: ruta.startswith("/api/v1/transporte/rutas"),
        _validacion_por_campo(_MENSAJES_TIPO_RUTA),
    ),
    (
        lambda ruta: ruta.startswith("/api/v1/alojamiento/huespedes/"),
        _validacion_por_campo(_MENSAJES_TIPO_CARGO_HUESPED),
    ),
    (
        lambda ruta: ruta.startswith("/api/v1/alojamiento/admin"),
        _validacion_por_campo(_MENSAJES_TIPO_ALOJAMIENTO),
    ),
]


async def manejar_error_validacion(
    request: Request, error: RequestValidationError
) -> JSONResponse:
    ruta = request.url.path
    errores = list(error.errors())
    for coincide, construir in _VALIDADORES_POR_RUTA:
        if coincide(ruta):
            return construir(request, errores)
    return _validacion_generica(request, errores)
