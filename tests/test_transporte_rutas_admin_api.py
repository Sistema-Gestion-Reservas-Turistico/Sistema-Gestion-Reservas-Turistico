import copy

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.transporte_rutas import (
    obtener_proveedor_mapas,
    obtener_repositorio_rutas,
)
from app.api.dependencies.usuarios import obtener_repositorio_usuarios
from app.main import app
from app.repositories.adapters.estimador_local_proveedor_mapas import (
    EstimadorLocalProveedorMapas,
)
from app.repositories.adapters.in_memory_ruta_transporte_repository import (
    InMemoryRutaTransporteRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt
from app.services.use_cases.cargar_rutas_transporte import CORREO_CONDUCTOR_DEMO


RUTA = "/api/v1/transporte/rutas"

PARADAS = [
    {"orden": 1, "nombre": "Terminal de Armenia", "tipo_parada": "ORIGEN", "latitud": 4.5339,
     "longitud": -75.6811, "hora_programada": "07:00", "es_punto_abordaje": True},
    {"orden": 2, "nombre": "Mirador de Boquía", "tipo_parada": "ATRACTIVO", "latitud": 4.6105,
     "longitud": -75.6156, "hora_programada": "07:35", "es_punto_abordaje": False},
    {"orden": 3, "nombre": "Reserva Natural Demo", "tipo_parada": "DESTINO", "latitud": 4.6372,
     "longitud": -75.5712, "hora_programada": "08:00", "es_punto_abordaje": False},
]
CUERPO_VALIDO = {"nombre": "Armenia - Salento", "id_destino": 15, "paradas": PARADAS}


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Administrador", usuario_id: int = 101) -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(usuario_id, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


@pytest.fixture
def cliente():
    app.dependency_overrides.clear()
    obtener_repositorio_rutas.cache_clear()  # el arranque vuelve a sembrar 44 y 45
    app.dependency_overrides[obtener_proveedor_mapas] = EstimadorLocalProveedorMapas
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    obtener_repositorio_rutas.cache_clear()


def cuerpo(**cambios) -> dict:
    return {**copy.deepcopy(CUERPO_VALIDO), **cambios}


def registrar(cliente: TestClient, **cambios):
    return cliente.post(RUTA, headers=encabezados(), json=cuerpo(**cambios))


def editar(cliente: TestClient, id_ruta, **cambios):
    return cliente.put(f"{RUTA}/{id_ruta}", headers=encabezados(), json=cuerpo(**cambios))


def parada(indice: int, **cambios) -> dict:
    return {**PARADAS[indice], **cambios}


# ── Caso 1 y Caso 3: registro exitoso y estructura ──────────────────────


def test_caso1_registro_exitoso_de_una_ruta(cliente: TestClient) -> None:
    respuesta = registrar(cliente)

    assert respuesta.status_code == 201
    cuerpo_respuesta = sin_timestamp(respuesta.json())
    id_ruta = cuerpo_respuesta["data"].pop("id_ruta")
    assert isinstance(id_ruta, int)
    assert cuerpo_respuesta == {
        "success": True,
        "message": "Ruta registrada exitosamente",
        "errorCode": None,
        "data": {
            "nombre": "Armenia - Salento",
            "id_destino": 15,
            "total_paradas": 3,
            "puntos_abordaje": 1,
            "estado": "ACTIVA",
        },
    }
    guardada = obtener_repositorio_rutas().obtener_por_id(id_ruta)
    assert [p.tipo_parada for p in guardada.paradas] == ["ORIGEN", "ATRACTIVO", "DESTINO"]


def test_caso3_estructura_exacta_de_la_respuesta(cliente: TestClient) -> None:
    respuesta = registrar(cliente).json()

    assert set(respuesta) == {"success", "message", "timestamp", "errorCode", "data"}
    tipos = {
        "id_ruta": int,
        "nombre": str,
        "id_destino": int,
        "total_paradas": int,
        "puntos_abordaje": int,
        "estado": str,
    }
    assert set(respuesta["data"]) == set(tipos)
    for campo, tipo in tipos.items():
        assert isinstance(respuesta["data"][campo], tipo), campo
    assert isinstance(respuesta["message"], str)
    assert respuesta["success"] is True


def test_no_choca_con_las_rutas_de_demostracion(cliente: TestClient) -> None:
    # Las rutas sembradas 44, 45 (HU-26) y 50 (HU-27) no tienen destino.
    assert registrar(cliente).json()["data"]["id_ruta"] == 51


# ── Caso 2: ruta duplicada ──────────────────────────────────────────────


def test_caso2_ruta_duplicada_responde_409(cliente: TestClient) -> None:
    assert registrar(cliente).status_code == 201
    respuesta = registrar(cliente, nombre="armenia - salento")

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error(
        "Ya existe una ruta con el mismo nombre para el destino", "CONFLICT"
    )


# ── Caso 4: menos de dos paradas y demás 400 ────────────────────────────


def test_caso4_ruta_con_una_sola_parada_responde_400(cliente: TestClient) -> None:
    respuesta = registrar(cliente, paradas=[PARADAS[0]])

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "La ruta debe tener al menos dos paradas con coordenadas válidas", "BAD_REQUEST"
    )


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"paradas": [PARADAS[0], {**PARADAS[2], "orden": 3}]}, "El orden de las paradas debe ser consecutivo empezando en 1"),
        ({"paradas": [parada(0, es_punto_abordaje=False), PARADAS[1]]}, "Al menos una parada debe ser punto de abordaje"),
        ({"paradas": [PARADAS[0], parada(1, latitud=95.0)]}, "La latitud de cada parada debe estar entre -90 y 90"),
        ({"paradas": [PARADAS[0], parada(1, longitud=200)]}, "La longitud de cada parada debe estar entre -180 y 180"),
        ({"paradas": [PARADAS[0], parada(1, latitud=None)]}, "Cada parada debe tener latitud y longitud"),
        ({"paradas": [PARADAS[0], parada(1, tipo_parada="AEROPUERTO")]}, "El tipo de parada AEROPUERTO no es un valor activo de la categoría TIPO_PARADA"),
        ({"paradas": [PARADAS[0], parada(1, hora_programada="7 am")]}, "La hora programada debe tener el formato HH:MM (24 horas)"),
        ({"nombre": ""}, "El nombre de la ruta es obligatorio"),
        ({"id_destino": None}, "El identificador del destino es obligatorio"),
    ],
)
def test_reglas_de_negocio_responden_400(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = registrar(cliente, **cambios)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(mensaje, "BAD_REQUEST")


def test_campos_obligatorios_omitidos_responden_400(cliente: TestClient) -> None:
    respuesta = cliente.post(RUTA, headers=encabezados(), json={})
    assert respuesta.status_code == 400
    assert respuesta.json()["message"] == "El nombre de la ruta es obligatorio"


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"paradas": [PARADAS[0], parada(1, latitud="4.6")]}, "La latitud de cada parada debe estar entre -90 y 90"),
        ({"paradas": [PARADAS[0], parada(1, orden="2")]}, "El orden de las paradas debe ser consecutivo empezando en 1"),
        ({"paradas": [PARADAS[0], parada(1, es_punto_abordaje="si")]}, "El campo es_punto_abordaje debe ser verdadero o falso"),
        ({"id_destino": "15"}, "El identificador del destino debe ser un entero positivo"),
        ({"paradas": "Terminal"}, "Las paradas deben ser una lista de objetos con orden, nombre, tipo_parada, latitud, longitud, hora_programada y es_punto_abordaje"),
    ],
)
def test_tipos_invalidos_responden_400(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = registrar(cliente, **cambios)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(mensaje, "VALIDATION_ERROR")


# ── Destino inexistente o inactivo (404) ────────────────────────────────


@pytest.mark.parametrize("id_destino", [9999, 16])
def test_destino_inexistente_o_inactivo_responde_404(cliente: TestClient, id_destino) -> None:
    respuesta = registrar(cliente, id_destino=id_destino)

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error(
        "No existe un destino activo con el identificador indicado", "NOT_FOUND"
    )


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryRutaTransporteRepository):
        def crear(self, ruta):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_rutas] = RepositorioCaido
    respuesta = registrar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible registrar la ruta", "SERVICE_UNAVAILABLE"
    )


# ── Edición (PUT) ───────────────────────────────────────────────────────


def test_editar_ruta_asignada_conserva_la_asignacion(cliente: TestClient) -> None:
    # La ruta 44 está asignada al vehículo del conductor demo (HU-26).
    respuesta = editar(cliente, 44, nombre="Armenia - Salento por Boquía")

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Ruta actualizada exitosamente",
        "errorCode": None,
        "data": {
            "id_ruta": 44,
            "nombre": "Armenia - Salento por Boquía",
            "id_destino": 15,
            "total_paradas": 3,
            "puntos_abordaje": 1,
            "estado": "ACTIVA",
        },
    }
    assert obtener_repositorio_rutas().obtener_por_id(44).id_vehiculo == 1

    # El conductor sigue viendo su ruta, ya con las paradas nuevas.
    conductor = obtener_repositorio_usuarios().buscar_por_correo(CORREO_CONDUCTOR_DEMO)
    mapa = cliente.get(f"{RUTA}/44/mapa", headers=encabezados("Conductor", conductor.id))
    assert mapa.status_code == 200
    assert [p["nombre"] for p in mapa.json()["data"]["puntos"]] == [
        "Terminal de Armenia", "Mirador de Boquía", "Reserva Natural Demo",
    ]


def test_editar_errores(cliente: TestClient) -> None:
    id_ruta = registrar(cliente).json()["data"]["id_ruta"]
    otra = registrar(cliente, nombre="Otra ruta").json()["data"]["id_ruta"]

    respuesta = editar(cliente, "abc")
    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "El identificador de la ruta no es válido", "BAD_REQUEST"
    )
    respuesta = editar(cliente, 9999)
    assert (respuesta.status_code, respuesta.json()["message"]) == (
        404, "No existe una ruta con el identificador indicado",
    )
    assert editar(cliente, otra).status_code == 409
    assert editar(cliente, id_ruta, paradas=[PARADAS[0]]).status_code == 400
    assert editar(cliente, id_ruta, id_destino=16).status_code == 404


def test_editar_con_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryRutaTransporteRepository):
        def obtener_por_id(self, id_ruta):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_rutas] = RepositorioCaido
    respuesta = editar(cliente, 44)

    assert respuesta.status_code == 503
    assert respuesta.json()["message"] == "No fue posible actualizar la ruta"


# ── Seguridad: 401 y 403 ────────────────────────────────────────────────


def test_sin_token_o_token_invalido_responde_401(cliente: TestClient) -> None:
    assert cliente.post(RUTA, json=CUERPO_VALIDO).status_code == 401
    assert cliente.put(f"{RUTA}/44", json=CUERPO_VALIDO).status_code == 401
    assert cliente.post(
        RUTA, headers={"Authorization": "Bearer invalido"}, json=CUERPO_VALIDO
    ).status_code == 401


@pytest.mark.parametrize("rol", ["Conductor", "Cliente"])
def test_rol_distinto_de_administrador_responde_403(cliente: TestClient, rol) -> None:
    for respuesta in (
        cliente.post(RUTA, headers=encabezados(rol), json=CUERPO_VALIDO),
        cliente.put(f"{RUTA}/44", headers=encabezados(rol), json=CUERPO_VALIDO),
    ):
        assert respuesta.status_code == 403
        assert respuesta.json()["errorCode"] == "FORBIDDEN"


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_crear_y_editar(cliente: TestClient) -> None:
    rutas = cliente.get("/openapi.json").json()["paths"]
    crear = rutas[RUTA]["post"]
    editar_op = rutas[f"{RUTA}/{{id_ruta}}"]["put"]

    assert set(crear["responses"]) == {"201", "400", "401", "403", "404", "409", "503"}
    assert set(editar_op["responses"]) == {"200", "400", "401", "403", "404", "409", "503"}
    ejemplo_201 = crear["responses"]["201"]["content"]["application/json"]["example"]
    assert ejemplo_201["message"] == "Ruta registrada exitosamente"
    assert ejemplo_201["data"]["total_paradas"] == 3
    ejemplo_400 = crear["responses"]["400"]["content"]["application/json"]["example"]
    assert ejemplo_400["message"] == "La ruta debe tener al menos dos paradas con coordenadas válidas"
    assert ejemplo_400["errorCode"] == "BAD_REQUEST"
    assert "requestBody" in crear and "requestBody" in editar_op
    # El mapa de HU-26 sigue documentado en la misma ruta base.
    assert "get" in rutas[f"{RUTA}/{{id_ruta}}/mapa"]
