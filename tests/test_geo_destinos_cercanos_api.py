import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.destinos import (
    obtener_repositorio_destinos,
    obtener_repositorio_territorios,
)
from app.domain.entities.destino import Destino
from app.domain.entities.municipio import MunicipioTerritorial
from app.main import app
from app.repositories.adapters.in_memory_destino_repository import (
    InMemoryDestinoRepository,
)
from app.repositories.adapters.in_memory_territorio_repository import (
    InMemoryTerritorioRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt


RUTA = "/api/v1/geo/destinos/cercanos"
REFERENCIA = {"latitud": 4.5339, "longitud": -75.6811}


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Cliente") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(101, rol)}"}


@pytest.fixture
def destinos() -> InMemoryDestinoRepository:
    repo = InMemoryDestinoRepository()
    for destino in (
        Destino(22, "Valle de Cocora Demo", 63690, latitud=4.6380, longitud=-75.4870),
        Destino(15, "Reserva Natural Demo", 63690, latitud=4.6372, longitud=-75.5712),
        Destino(23, "Termales de Salamina Demo", 17653, latitud=5.40, longitud=-75.03),
        Destino(16, "Inactivo", 63690, latitud=4.6372, longitud=-75.5712, activo=False),
        Destino(20, "Sin coordenadas", 63690),
    ):
        repo.crear_si_no_existe(destino)
    return repo


@pytest.fixture
def cliente(destinos):
    territorios = InMemoryTerritorioRepository()
    territorios.crear_municipio_si_no_existe(
        MunicipioTerritorial(63690, 4.55, 4.72, -75.66, -75.46, "Salento", 63)
    )
    territorios.crear_municipio_si_no_existe(
        MunicipioTerritorial(17653, 5.35, 5.45, -75.10, -74.95, "Salamina", 17)
    )
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_destinos] = proveer(destinos)
    app.dependency_overrides[obtener_repositorio_territorios] = proveer(territorios)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def consultar(cliente: TestClient, rol: str = "Cliente", **parametros):
    return cliente.get(RUTA, params=parametros, headers=encabezados(rol))


# ── Caso 1 y Caso 3: destinos dentro del radio y estructura ─────────────


def test_caso1_destinos_dentro_del_radio(cliente: TestClient) -> None:
    respuesta = consultar(cliente, **REFERENCIA, radio_km=50)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Consulta de destinos cercanos exitosa",
        "errorCode": None,
        "data": {
            "referencia": REFERENCIA,
            "radio_km": 50.0,
            "total": 2,
            "destinos": [
                {"id_destino": 15, "nombre": "Reserva Natural Demo", "municipio": "Salento", "distancia_km": 16.7},
                {"id_destino": 22, "nombre": "Valle de Cocora Demo", "municipio": "Salento", "distancia_km": 24.4},
            ],
        },
    }


def test_caso1_todos_dentro_del_radio_y_ordenados(cliente: TestClient) -> None:
    destinos = consultar(cliente, **REFERENCIA, radio_km=50).json()["data"]["destinos"]
    distancias = [d["distancia_km"] for d in destinos]
    assert all(d <= 50 for d in distancias)
    assert distancias == sorted(distancias)


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = consultar(cliente, **REFERENCIA).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"referencia", "radio_km", "total", "destinos"}
    assert set(data["referencia"]) == {"latitud", "longitud"}
    assert all(isinstance(v, float) for v in data["referencia"].values())
    assert isinstance(data["radio_km"], float)
    assert isinstance(data["total"], int) and data["total"] == len(data["destinos"])
    for destino in data["destinos"]:
        assert set(destino) == {"id_destino", "nombre", "municipio", "distancia_km"}
        assert isinstance(destino["id_destino"], int)
        assert isinstance(destino["nombre"], str) and isinstance(destino["municipio"], str)
        assert isinstance(destino["distancia_km"], float)
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


def test_radio_por_defecto_es_50(cliente: TestClient) -> None:
    data = consultar(cliente, **REFERENCIA).json()["data"]
    assert data["radio_km"] == 50.0
    assert [d["id_destino"] for d in data["destinos"]] == [15, 22]


def test_respeta_el_limite(cliente: TestClient) -> None:
    data = consultar(cliente, **REFERENCIA, radio_km=500, limite=1).json()["data"]
    assert (data["total"], [d["id_destino"] for d in data["destinos"]]) == (1, [15])


def test_radio_amplio_incluye_otros_municipios(cliente: TestClient) -> None:
    destinos = consultar(cliente, **REFERENCIA, radio_km=500).json()["data"]["destinos"]
    assert [(d["id_destino"], d["municipio"]) for d in destinos] == [
        (15, "Salento"), (22, "Salento"), (23, "Salamina"),
    ]


@pytest.mark.parametrize("rol", ["Cliente", "Administrador", "Conductor"])
def test_cualquier_rol_autenticado_puede_consultar(cliente: TestClient, rol) -> None:
    assert consultar(cliente, rol, **REFERENCIA).status_code == 200


# ── Caso 2: sin destinos dentro del radio ───────────────────────────────


def test_caso2_sin_destinos_dentro_del_radio(cliente: TestClient) -> None:
    respuesta = consultar(cliente, **REFERENCIA, radio_km=1)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "No existen destinos dentro del radio indicado",
        "errorCode": "NO_RESULTS",
        "data": {"referencia": REFERENCIA, "radio_km": 1.0, "total": 0, "destinos": []},
    }


# ── Caso 4 y demás 400 ──────────────────────────────────────────────────


def test_caso4_referencia_incompleta(cliente: TestClient) -> None:
    respuesta = consultar(cliente, latitud=4.5339)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "Debe indicar la latitud y la longitud de referencia",
        "errorCode": "BAD_REQUEST",
        "data": None,
    }


@pytest.mark.parametrize(
    ("parametros", "mensaje"),
    [
        ({}, "Debe indicar la latitud y la longitud de referencia"),
        ({"longitud": -75.6}, "Debe indicar la latitud y la longitud de referencia"),
        ({"latitud": 100, "longitud": 0}, "La latitud debe estar entre -90 y 90"),
        ({"latitud": "abc", "longitud": 0}, "La latitud debe estar entre -90 y 90"),
        ({"latitud": 0, "longitud": -181}, "La longitud debe estar entre -180 y 180"),
        ({**REFERENCIA, "radio_km": 0}, "El radio_km debe ser un número mayor a 0"),
        ({**REFERENCIA, "radio_km": "x"}, "El radio_km debe ser un número mayor a 0"),
        ({**REFERENCIA, "limite": 0}, "El limite debe ser un número entero mayor a 0"),
        ({**REFERENCIA, "limite": "tres"}, "El limite debe ser un número entero mayor a 0"),
    ],
)
def test_parametros_invalidos_responden_400(cliente: TestClient, parametros, mensaje) -> None:
    respuesta = consultar(cliente, **parametros)
    assert respuesta.status_code == 400
    assert respuesta.json()["message"] == mensaje


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryDestinoRepository):
        def listar_activos_con_coordenadas(self):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_destinos] = proveer(RepositorioCaido())
    respuesta = consultar(cliente, **REFERENCIA)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "No fue posible consultar los destinos cercanos",
        "errorCode": "SERVICE_UNAVAILABLE",
        "data": None,
    }


# ── Seguridad y convivencia con /{id_destino} ───────────────────────────


def test_sin_token_o_token_invalido_responde_401(cliente: TestClient) -> None:
    assert cliente.get(RUTA, params=REFERENCIA).status_code == 401
    assert cliente.get(RUTA, params=REFERENCIA, headers={"Authorization": "Bearer x"}).status_code == 401


def test_cercanos_no_se_confunde_con_la_ficha_del_destino(cliente: TestClient) -> None:
    respuesta = consultar(cliente)
    assert respuesta.json()["message"] != "El identificador del destino no es válido"


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][RUTA]["get"]

    assert set(operacion["responses"]) == {"200", "400", "401", "503"}
    assert {p["name"] for p in operacion["parameters"]} == {
        "latitud", "longitud", "radio_km", "limite",
    }
    ejemplos = operacion["responses"]["200"]["content"]["application/json"]["examples"]
    exito = ejemplos["con_resultados"]["value"]
    assert exito["data"]["destinos"][0]["distancia_km"] == 16.7
    vacio = ejemplos["sin_resultados"]["value"]
    assert (vacio["success"], vacio["message"]) == (False, "No existen destinos dentro del radio indicado")
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "Debe indicar la latitud y la longitud de referencia"
