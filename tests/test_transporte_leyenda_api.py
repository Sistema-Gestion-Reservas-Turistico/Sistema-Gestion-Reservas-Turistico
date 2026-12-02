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
    return f"/api/v1/transporte/rutas/{id_ruta}/leyenda"


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Cliente") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(1, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


@pytest.fixture
def cliente():
    """Precondición: la ruta 44 tiene paradas de dos tipos."""
    rutas = InMemoryRutaTransporteRepository()
    rutas.crear_si_no_existe(RutaTransporte(44, "Armenia - Salento", paradas=(
        ParadaRuta(1, "Terminal de Armenia", tipo_parada="ORIGEN"),
        ParadaRuta(2, "Mirador de Salento", tipo_parada="ATRACTIVO"),
        ParadaRuta(3, "Reserva Natural Demo", tipo_parada="ATRACTIVO"),
    )))
    rutas.crear_si_no_existe(RutaTransporte(50, "Sin paradas"))
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_rutas] = proveer(rutas)
    # TIPO_PARADA son los parámetros sembrados al arrancar (HU-02).
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def consultar(cliente: TestClient, id_ruta=44, rol="Cliente"):
    return cliente.get(ruta(id_ruta), headers=encabezados(rol))


# ── Caso 1 y Caso 3: leyenda y estructura ───────────────────────────────


def test_caso1_leyenda_con_dos_tipos(cliente: TestClient) -> None:
    respuesta = consultar(cliente)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Consulta de leyenda de paradas exitosa",
        "errorCode": None,
        "data": {
            "id_ruta": 44,
            "leyenda": [
                {"tipo_parada": "ORIGEN", "nombre": "Origen", "icono": "bus"},
                {"tipo_parada": "ATRACTIVO", "nombre": "Atractivo turístico", "icono": "camara"},
            ],
            "paradas": [
                {"orden": 1, "nombre": "Terminal de Armenia", "tipo_parada": "ORIGEN", "icono": "bus"},
                {"orden": 2, "nombre": "Mirador de Salento", "tipo_parada": "ATRACTIVO", "icono": "camara"},
                {"orden": 3, "nombre": "Reserva Natural Demo", "tipo_parada": "ATRACTIVO", "icono": "camara"},
            ],
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = consultar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_ruta", "leyenda", "paradas"}
    assert isinstance(data["id_ruta"], int)
    for tipo in data["leyenda"]:
        assert set(tipo) == {"tipo_parada", "nombre", "icono"}
    for parada in data["paradas"]:
        assert set(parada) == {"orden", "nombre", "tipo_parada", "icono"}
        assert isinstance(parada["orden"], int)
    tipos = [t["tipo_parada"] for t in data["leyenda"]]
    assert len(tipos) == len(set(tipos))
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


@pytest.mark.parametrize("rol", ["Cliente", "Administrador", "Conductor", "Guía"])
def test_cualquier_rol_autenticado_puede_consultar(cliente: TestClient, rol) -> None:
    assert consultar(cliente, rol=rol).status_code == 200


def test_ruta_sin_paradas(cliente: TestClient) -> None:
    cuerpo = sin_timestamp(consultar(cliente, 50).json())
    assert cuerpo == {
        "success": False,
        "message": "La ruta no tiene paradas registradas",
        "errorCode": "NO_RESULTS",
        "data": {"id_ruta": 50, "leyenda": [], "paradas": []},
    }


# ── Caso 2: ruta inexistente ────────────────────────────────────────────


def test_caso2_ruta_inexistente(cliente: TestClient) -> None:
    respuesta = consultar(cliente, 9999)

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error("No existe una ruta con el identificador indicado", "NOT_FOUND")


# ── Caso 4: identificador inválido ──────────────────────────────────────


def test_caso4_identificador_invalido(cliente: TestClient) -> None:
    respuesta = consultar(cliente, "abc")

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error("El identificador de la ruta no es válido", "BAD_REQUEST")


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryRutaTransporteRepository):
        def obtener_por_id(self, id_ruta):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_rutas] = proveer(RepositorioCaido())
    respuesta = consultar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible consultar la leyenda de la ruta", "SERVICE_UNAVAILABLE"
    )


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_o_token_invalido_responde_401(cliente: TestClient) -> None:
    assert cliente.get(ruta(44)).status_code == 401
    assert cliente.get(ruta(44), headers={"Authorization": "Bearer x"}).status_code == 401


# ── Con los datos sembrados ─────────────────────────────────────────────


def test_ruta_demo_44() -> None:
    app.dependency_overrides.clear()
    with TestClient(app) as c:
        data = c.get(ruta(44), headers=encabezados()).json()["data"]
        assert [t["tipo_parada"] for t in data["leyenda"]] == ["ORIGEN", "ATRACTIVO", "DESTINO"]
        assert [p["icono"] for p in data["paradas"]] == ["bus", "camara", "bandera"]


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_ruta}")]["get"]

    assert set(operacion["responses"]) == {"200", "400", "401", "404", "503"}
    assert any(p["name"] == "id_ruta" and p["in"] == "path" for p in operacion["parameters"])
    exito = operacion["responses"]["200"]["content"]["application/json"]["example"]
    assert [t["icono"] for t in exito["data"]["leyenda"]] == ["bus", "camara"]
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "El identificador de la ruta no es válido"
