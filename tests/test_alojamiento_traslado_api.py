from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.huespedes import obtener_repositorio_huespedes
from app.domain.entities.huesped import LIMPIEZA_EN_LIMPIEZA, OCUPACION_OCUPADA, Habitacion, Huesped
from app.main import app
from app.repositories.adapters.in_memory_huesped_repository import InMemoryHuespedRepository
from app.services.security.jwt_tokens import crear_token_jwt


GUIA = 5
CUERPO = {"id_habitacion_destino": 204, "motivo": "Ruido en la habitación"}


def ruta(id_huesped) -> str:
    return f"/api/v1/alojamiento/huespedes/{id_huesped}/habitacion"


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Guía", id_usuario: int = GUIA) -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(id_usuario, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


def repositorio_de_prueba() -> InMemoryHuespedRepository:
    """7001 en la 101; 204 libre y limpia; 205 ocupada; 206 en limpieza."""
    repo = InMemoryHuespedRepository()
    for habitacion in (
        Habitacion(101, 27, "101", "DOBLE", 2, ocupacion=OCUPACION_OCUPADA),
        Habitacion(204, 27, "204", "DOBLE", 2),
        Habitacion(205, 27, "205", "DOBLE", 2, ocupacion=OCUPACION_OCUPADA),
        Habitacion(206, 27, "206", "DOBLE", 2, limpieza=LIMPIEZA_EN_LIMPIEZA),
    ):
        repo.crear_habitacion_si_no_existe(habitacion)
    repo.crear_si_no_existe(Huesped(7001, "Laura", 301, GUIA, id_habitacion=101, personas=2))
    repo.crear_si_no_existe(Huesped(7003, "Otro", 302, id_guia=99, id_habitacion=205))
    return repo


@pytest.fixture
def cliente():
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_huespedes] = proveer(repositorio_de_prueba())
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def trasladar(cliente: TestClient, id_huesped=7001, cuerpo=None, rol="Guía"):
    return cliente.put(ruta(id_huesped), headers=encabezados(rol), json=CUERPO if cuerpo is None else cuerpo)


# ── Caso 1 y Caso 3 ─────────────────────────────────────────────────────


def test_caso1_traslado_exitoso(cliente: TestClient) -> None:
    respuesta = trasladar(cliente)

    assert respuesta.status_code == 200
    cuerpo = sin_timestamp(respuesta.json())
    fecha = cuerpo["data"].pop("fecha_traslado")
    assert cuerpo == {
        "success": True,
        "message": "Huésped trasladado exitosamente",
        "errorCode": None,
        "data": {
            "id_huesped": 7001,
            "habitacion_anterior": "101",
            "habitacion_nueva": "204",
            "tipo_habitacion": "DOBLE",
            "motivo": "Ruido en la habitación",
        },
    }
    assert fecha.endswith("-05:00")


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = trasladar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_huesped", "habitacion_anterior", "habitacion_nueva", "tipo_habitacion", "motivo", "fecha_traslado"}
    assert isinstance(data["id_huesped"], int)
    for campo in ("habitacion_anterior", "habitacion_nueva", "tipo_habitacion", "motivo", "fecha_traslado"):
        assert isinstance(data[campo], str), campo
    assert datetime.fromisoformat(data["fecha_traslado"]).tzinfo is not None
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


def test_actualiza_la_ocupacion(cliente: TestClient) -> None:
    trasladar(cliente)
    repo = app.dependency_overrides[obtener_repositorio_huespedes]()
    assert (repo.obtener_habitacion(101).ocupacion, repo.obtener_habitacion(101).limpieza) == ("LIBRE", "EN_LIMPIEZA")
    assert repo.obtener_habitacion(204).ocupacion == "OCUPADA"


# ── Caso 2: destino no disponible ───────────────────────────────────────


def test_caso2_habitacion_ocupada(cliente: TestClient) -> None:
    respuesta = trasladar(cliente, cuerpo={"id_habitacion_destino": 205})

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error(
        "La habitación de destino no está disponible: está OCUPADA", "CONFLICT"
    )


def test_habitacion_en_limpieza(cliente: TestClient) -> None:
    respuesta = trasladar(cliente, cuerpo={"id_habitacion_destino": 206})
    assert (respuesta.status_code, respuesta.json()["message"]) == (
        409, "La habitación de destino no está disponible: está EN_LIMPIEZA",
    )


# ── Caso 4 y demás 400 ──────────────────────────────────────────────────


def test_caso4_cuerpo_vacio(cliente: TestClient) -> None:
    respuesta = trasladar(cliente, cuerpo={})

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error("Debe indicar la habitación de destino", "BAD_REQUEST")


def test_caso4_sin_cuerpo(cliente: TestClient) -> None:
    respuesta = cliente.put(ruta(7001), headers=encabezados())
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, "Debe indicar la habitación de destino")


@pytest.mark.parametrize(
    ("cuerpo", "mensaje"),
    [
        ({"id_habitacion_destino": "204"}, "El identificador de la habitación de destino debe ser un entero positivo"),
        ({"id_habitacion_destino": 204, "motivo": 5}, "El motivo del traslado debe ser texto"),
    ],
)
def test_tipos_invalidos_responden_400_en_espanol(cliente: TestClient, cuerpo, mensaje) -> None:
    respuesta = trasladar(cliente, cuerpo=cuerpo)
    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(mensaje, "VALIDATION_ERROR")


def test_id_de_huesped_invalido(cliente: TestClient) -> None:
    respuesta = trasladar(cliente, "abc")
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, "El identificador del huésped no es válido")


# ── 404 ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("id_huesped", [9999, 7003])
def test_huesped_inexistente_o_de_otro_guia(cliente: TestClient, id_huesped) -> None:
    respuesta = trasladar(cliente, id_huesped)
    assert respuesta.status_code == 404
    assert respuesta.json()["message"] == "No existe un huésped de sus tours con el identificador indicado"


def test_habitacion_inexistente(cliente: TestClient) -> None:
    respuesta = trasladar(cliente, cuerpo={"id_habitacion_destino": 999})
    assert sin_timestamp(respuesta.json()) == error("No existe la habitación de destino indicada", "NOT_FOUND")


# ── Caso 5 ──────────────────────────────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryHuespedRepository):
        def trasladar(self, id_huesped, id_habitacion_destino):
            raise ConnectionError("BD no disponible")

    repo = RepositorioCaido()
    repo.crear_habitacion_si_no_existe(Habitacion(204, 27, "204", "DOBLE", 2))
    repo.crear_si_no_existe(Huesped(7001, "Laura", 301, GUIA, id_habitacion=101))
    app.dependency_overrides[obtener_repositorio_huespedes] = proveer(repo)
    respuesta = trasladar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error("No fue posible trasladar al huésped", "SERVICE_UNAVAILABLE")


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.put(ruta(7001), json=CUERPO).status_code == 401


@pytest.mark.parametrize("rol", ["Cliente", "Administrador", "Conductor"])
def test_rol_distinto_de_guia_responde_403(cliente: TestClient, rol) -> None:
    respuesta = trasladar(cliente, rol=rol)
    assert respuesta.status_code == 403
    assert respuesta.json()["message"] == "Solo un usuario con rol Guía puede trasladar huéspedes de habitación"


# ── Datos de demostración con el guía demo ──────────────────────────────


def test_demo_con_el_guia_de_prueba() -> None:
    app.dependency_overrides.clear()
    obtener_repositorio_huespedes.cache_clear()
    try:
        with TestClient(app) as c:
            token = c.post(
                "/api/v1/auth/login", json={"correo": "guia.demo@correo.com", "password": "Viaje2026"}
            ).json()["data"]["token"]
            h = {"Authorization": f"Bearer {token}"}
            assert c.put(ruta(7001), headers=h, json={"id_habitacion_destino": 205}).status_code == 409
            assert c.put(ruta(7001), headers=h, json={"id_habitacion_destino": 207}).status_code == 409
            assert c.put(ruta(7001), headers=h, json={"id_habitacion_destino": 2801}).status_code == 409
            exito = c.put(ruta(7001), headers=h, json=CUERPO)
            assert (exito.status_code, exito.json()["data"]["habitacion_nueva"]) == (200, "204")
    finally:
        obtener_repositorio_huespedes.cache_clear()


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_huesped}")]["put"]

    assert set(operacion["responses"]) == {"200", "400", "401", "403", "404", "409", "503"}
    cuerpo = operacion["requestBody"]["content"]["application/json"]["schema"]
    # Cuerpo opcional: anyOf [TrasladarHuespedRequest, null].
    assert any(opcion.get("$ref", "").endswith("TrasladarHuespedRequest") for opcion in cuerpo["anyOf"])
    exito = operacion["responses"]["200"]["content"]["application/json"]["example"]
    assert (exito["data"]["habitacion_anterior"], exito["data"]["habitacion_nueva"]) == ("101", "204")
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "Debe indicar la habitación de destino"
