import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.transporte_rutas import obtener_repositorio_rutas
from app.domain.entities.ruta_transporte import ParadaRuta, RutaTransporte
from app.main import app
from app.repositories.adapters.in_memory_ruta_transporte_repository import (
    InMemoryRutaTransporteRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt


def ruta(id_ruta) -> str:
    return f"/api/v1/transporte/rutas/{id_ruta}/paradas"


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Guía") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(5, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


@pytest.fixture
def cliente():
    """Precondiciones: ruta 44 con tres paradas; ruta 50 sin paradas."""
    rutas = InMemoryRutaTransporteRepository()
    rutas.crear_si_no_existe(RutaTransporte(44, "Armenia - Salento", paradas=(
        ParadaRuta(3, "Reserva Natural Demo", tipo_parada="ATRACTIVO", hora_programada="09:00"),
        ParadaRuta(1, "Terminal de Armenia", tipo_parada="ORIGEN", hora_programada="07:00"),
        ParadaRuta(2, "Mirador de Salento", tipo_parada="INTERMEDIA", hora_programada="08:00"),
    )))
    rutas.crear_si_no_existe(RutaTransporte(50, "Sin paradas"))
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_rutas] = proveer(rutas)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def consultar(cliente: TestClient, id_ruta=44, rol="Guía"):
    return cliente.get(ruta(id_ruta), headers=encabezados(rol))


# ── Caso 1 y Caso 3: paradas en orden y estructura ──────────────────────


def test_caso1_consulta_de_paradas_en_orden(cliente: TestClient) -> None:
    respuesta = consultar(cliente)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Consulta de paradas exitosa",
        "errorCode": None,
        "data": {
            "id_ruta": 44,
            "total": 3,
            "paradas": [
                {"orden": 1, "nombre": "Terminal de Armenia", "tipo_parada": "ORIGEN", "hora_programada": "07:00"},
                {"orden": 2, "nombre": "Mirador de Salento", "tipo_parada": "INTERMEDIA", "hora_programada": "08:00"},
                {"orden": 3, "nombre": "Reserva Natural Demo", "tipo_parada": "ATRACTIVO", "hora_programada": "09:00"},
            ],
        },
    }


def test_caso1_ordenadas_por_hora(cliente: TestClient) -> None:
    horas = [p["hora_programada"] for p in consultar(cliente).json()["data"]["paradas"]]
    assert horas == sorted(horas)


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = consultar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_ruta", "total", "paradas"}
    assert isinstance(data["id_ruta"], int) and isinstance(data["total"], int)
    for parada in data["paradas"]:
        assert set(parada) == {"orden", "nombre", "tipo_parada", "hora_programada"}
        assert isinstance(parada["orden"], int)
        for campo in ("nombre", "tipo_parada", "hora_programada"):
            assert isinstance(parada[campo], str), campo
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


# ── Caso 2: ruta sin paradas ────────────────────────────────────────────


def test_caso2_ruta_sin_paradas(cliente: TestClient) -> None:
    respuesta = consultar(cliente, 50)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "La ruta no tiene paradas programadas",
        "errorCode": "NO_RESULTS",
        "data": {"id_ruta": 50, "total": 0, "paradas": []},
    }


# ── Caso 4: identificador inválido y 404 ────────────────────────────────


def test_caso4_identificador_invalido_responde_400(cliente: TestClient) -> None:
    respuesta = consultar(cliente, "abc")

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error("El identificador de la ruta no es válido", "BAD_REQUEST")


def test_ruta_inexistente_responde_404(cliente: TestClient) -> None:
    respuesta = consultar(cliente, 9999)
    assert (respuesta.status_code, respuesta.json()["message"]) == (404, "No existe una ruta con el identificador indicado")


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryRutaTransporteRepository):
        def obtener_por_id(self, id_ruta):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_rutas] = proveer(RepositorioCaido())
    respuesta = consultar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible consultar las paradas de la ruta", "SERVICE_UNAVAILABLE"
    )


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.get(ruta(44)).status_code == 401


@pytest.mark.parametrize("rol", ["Cliente", "Administrador", "Conductor"])
def test_rol_distinto_de_guia_responde_403(cliente: TestClient, rol) -> None:
    respuesta = consultar(cliente, rol=rol)

    assert respuesta.status_code == 403
    assert sin_timestamp(respuesta.json()) == error(
        "Solo un usuario con rol Guía puede consultar las paradas de la ruta", "FORBIDDEN"
    )


def test_el_mapa_sigue_siendo_solo_para_conductores(cliente: TestClient) -> None:
    respuesta = cliente.get("/api/v1/transporte/rutas/44/mapa", headers=encabezados())
    assert respuesta.status_code == 403


# ── Con el guía demo y los datos sembrados ──────────────────────────────


def test_guia_demo_con_login_real() -> None:
    app.dependency_overrides.clear()
    with TestClient(app) as c:
        token = c.post("/api/v1/auth/login", json={"correo": "guia.demo@correo.com", "password": "Viaje2026"}).json()["data"]["token"]
        h = {"Authorization": f"Bearer {token}"}
        assert [p["hora_programada"] for p in c.get(ruta(44), headers=h).json()["data"]["paradas"]] == ["07:00", "07:45", "08:30"]
        assert c.get(ruta(50), headers=h).json()["success"] is False


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_ruta}")]["get"]

    assert set(operacion["responses"]) == {"200", "400", "401", "403", "404", "503"}
    assert any(p["name"] == "id_ruta" and p["in"] == "path" for p in operacion["parameters"])
    ejemplos = operacion["responses"]["200"]["content"]["application/json"]["examples"]
    assert [p["hora_programada"] for p in ejemplos["con_paradas"]["value"]["data"]["paradas"]] == ["07:00", "08:00", "09:00"]
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "El identificador de la ruta no es válido"
