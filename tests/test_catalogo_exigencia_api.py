import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.paquetes import obtener_repositorio_paquetes
from app.main import app
from app.repositories.adapters.in_memory_paquete_turistico_repository import (
    InMemoryPaqueteTuristicoRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt


RUTA = "/api/v1/paquetes/catalogo"


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Cliente") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(101, rol)}"}


@pytest.fixture
def cliente():
    # Paquetes demo: 301 AVENTURA/MEDIO y 302 GASTRONOMICO/BAJO publicados;
    # 303 AVENTURA/ALTO en BORRADOR.
    app.dependency_overrides.clear()
    obtener_repositorio_paquetes.cache_clear()
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    obtener_repositorio_paquetes.cache_clear()


def consultar(cliente: TestClient, rol: str = "Cliente", **parametros):
    return cliente.get(RUTA, params=parametros, headers=encabezados(rol))


PAQUETE_301 = {
    "id_paquete": 301,
    "nombre": "Aventura en el Valle de Cocora",
    "categoria": "AVENTURA",
    "nivel_exigencia": "MEDIO",
    "destino": "Reserva Natural Demo",
    "duracion_dias": 4,
    "fecha_inicio": "2027-04-09",
    "precio": 2450000,
}


# ── Caso 1 y Caso 3: filtro por nivel y estructura ──────────────────────


def test_caso1_filtro_por_nivel(cliente: TestClient) -> None:
    respuesta = consultar(cliente, nivel_exigencia="MEDIO")

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Consulta del catálogo por exigencia física exitosa",
        "errorCode": None,
        "data": {"nivel_exigencia": "MEDIO", "total": 1, "paquetes": [PAQUETE_301]},
    }


def test_caso1_solo_paquetes_del_nivel(cliente: TestClient) -> None:
    paquetes = consultar(cliente, nivel_exigencia="BAJO").json()["data"]["paquetes"]
    assert [p["id_paquete"] for p in paquetes] == [302]
    assert all(p["nivel_exigencia"] == "BAJO" for p in paquetes)


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = consultar(cliente, nivel_exigencia="MEDIO").json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"nivel_exigencia", "total", "paquetes"}
    assert isinstance(data["nivel_exigencia"], str) and isinstance(data["total"], int)
    for paquete in data["paquetes"]:
        assert set(paquete) == set(PAQUETE_301)
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


# ── Caso 2: nivel sin paquetes publicados ───────────────────────────────


def test_caso2_nivel_sin_paquetes_publicados(cliente: TestClient) -> None:
    respuesta = consultar(cliente, nivel_exigencia="ALTO")

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "No existen paquetes publicados para el nivel de exigencia indicado",
        "errorCode": "NO_RESULTS",
        "data": {"nivel_exigencia": "ALTO", "total": 0, "paquetes": []},
    }


# ── Combinación con categoría ───────────────────────────────────────────


def test_combinado_con_categoria(cliente: TestClient) -> None:
    respuesta = consultar(cliente, categoria="AVENTURA", nivel_exigencia="MEDIO")

    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Consulta del catálogo por exigencia física exitosa",
        "errorCode": None,
        "data": {"categoria": "AVENTURA", "nivel_exigencia": "MEDIO", "total": 1, "paquetes": [PAQUETE_301]},
    }


def test_combinado_sin_resultados(cliente: TestClient) -> None:
    cuerpo = consultar(cliente, categoria="GASTRONOMICO", nivel_exigencia="MEDIO").json()
    assert (cuerpo["success"], cuerpo["errorCode"], cuerpo["data"]["total"]) == (False, "NO_RESULTS", 0)
    assert cuerpo["message"] == "No existen paquetes publicados para la categoría y el nivel de exigencia indicados"


def test_sin_nivel_el_contrato_de_hu51_no_cambia(cliente: TestClient) -> None:
    cuerpo = consultar(cliente, categoria="AVENTURA").json()
    assert set(cuerpo["data"]) == {"categoria", "total", "paquetes"}
    assert cuerpo["message"] == "Consulta del catálogo de paquetes exitosa"


# ── Caso 4: nivel inexistente ───────────────────────────────────────────


@pytest.mark.parametrize("nivel", ["EXTREMA", "MEDIA"])
def test_caso4_nivel_inexistente_responde_400(cliente: TestClient, nivel) -> None:
    respuesta = consultar(cliente, nivel_exigencia=nivel)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "El nivel de exigencia indicado no existe en el catálogo de parámetros",
        "errorCode": "BAD_REQUEST",
        "data": None,
    }


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryPaqueteTuristicoRepository):
        def listar(self):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_paquetes] = lambda: RepositorioCaido()
    respuesta = consultar(cliente, nivel_exigencia="MEDIO")

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "No fue posible consultar los paquetes por exigencia física",
        "errorCode": "SERVICE_UNAVAILABLE",
        "data": None,
    }


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.get(RUTA, params={"nivel_exigencia": "MEDIO"}).status_code == 401


@pytest.mark.parametrize("rol", ["Cliente", "Administrador", "Conductor"])
def test_cualquier_rol_autenticado_puede_consultar(cliente: TestClient, rol) -> None:
    assert consultar(cliente, rol, nivel_exigencia="MEDIO").status_code == 200


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_ambos_parametros(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][RUTA]["get"]

    nombres = {p["name"]: p for p in operacion["parameters"]}
    assert nombres["nivel_exigencia"]["required"] is False
    assert nombres["categoria"]["required"] is False
    ejemplos = operacion["responses"]["200"]["content"]["application/json"]["examples"]
    exito = ejemplos["por_exigencia"]["value"]
    assert exito["message"] == "Consulta del catálogo por exigencia física exitosa"
    assert exito["data"]["paquetes"][0]["nombre"] == "Aventura en el Eje Cafetero"
    vacio = ejemplos["exigencia_sin_resultados"]["value"]
    assert (vacio["success"], vacio["data"]["nivel_exigencia"]) == (False, "ALTO")
    assert "El nivel de exigencia indicado no existe" in operacion["description"]
