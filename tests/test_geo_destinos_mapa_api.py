import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.destinos import (
    obtener_proveedor_mapa_destino,
    obtener_repositorio_destinos,
)
from app.domain.entities.destino import Destino
from app.domain.exceptions.mapa_destino import ProveedorMapaDestinoNoDisponibleError
from app.domain.interfaces.mapa_destino import ProveedorMapaDestino
from app.main import app
from app.repositories.adapters.google_maps_mapa_destino import MapaDestinoLocal
from app.repositories.adapters.in_memory_destino_repository import (
    InMemoryDestinoRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt


def ruta(id_destino) -> str:
    return f"/api/v1/geo/destinos/{id_destino}/mapa"


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Cliente") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(101, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


class MapasCaidos(ProveedorMapaDestino):
    def generar_url_mapa(self, latitud, longitud):
        raise ProveedorMapaDestinoNoDisponibleError()


@pytest.fixture
def destinos() -> InMemoryDestinoRepository:
    repo = InMemoryDestinoRepository()
    repo.crear_si_no_existe(Destino(15, "Reserva Natural Demo", 63690, latitud=4.6372, longitud=-75.5712, estado_coordenadas="REGISTRADAS"))
    repo.crear_si_no_existe(Destino(17, "Reserva Natural Demo", 63001))  # sin coordenadas
    repo.crear_si_no_existe(Destino(16, "Inactivo", 63690, latitud=4.6, longitud=-75.5, activo=False))
    return repo


@pytest.fixture
def cliente(destinos):
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_destinos] = proveer(destinos)
    app.dependency_overrides[obtener_proveedor_mapa_destino] = proveer(MapaDestinoLocal())
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def consultar(cliente: TestClient, id_destino=15, rol="Cliente"):
    return cliente.get(ruta(id_destino), headers=encabezados(rol))


# ── Caso 1 y Caso 3: mapa con coordenadas y estructura ──────────────────


def test_caso1_mapa_generado_con_coordenadas_registradas(cliente: TestClient) -> None:
    respuesta = consultar(cliente)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Consulta de mapa del destino exitosa",
        "errorCode": None,
        "data": {
            "id_destino": 15,
            "nombre": "Reserva Natural Demo",
            "coordenadas": {"latitud": 4.6372, "longitud": -75.5712},
            "url_mapa": "https://www.google.com/maps?q=4.6372,-75.5712",
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = consultar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_destino", "nombre", "coordenadas", "url_mapa"}
    assert isinstance(data["id_destino"], int) and isinstance(data["nombre"], str)
    assert set(data["coordenadas"]) == {"latitud", "longitud"}
    assert all(isinstance(v, float) for v in data["coordenadas"].values())
    assert isinstance(data["url_mapa"], str)
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


@pytest.mark.parametrize("rol", ["Cliente", "Administrador", "Conductor"])
def test_cualquier_rol_autenticado_puede_consultar(cliente: TestClient, rol) -> None:
    assert consultar(cliente, rol=rol).status_code == 200


# ── Caso 2: destino sin coordenadas ─────────────────────────────────────


def test_caso2_destino_sin_coordenadas(cliente: TestClient) -> None:
    respuesta = consultar(cliente, 17)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "El destino no tiene coordenadas registradas",
        "errorCode": "NO_RESULTS",
        "data": {"id_destino": 17, "nombre": "Reserva Natural Demo", "coordenadas": None, "url_mapa": None},
    }


def test_sin_coordenadas_no_se_afecta_si_google_esta_caido(cliente: TestClient) -> None:
    app.dependency_overrides[obtener_proveedor_mapa_destino] = proveer(MapasCaidos())
    assert consultar(cliente, 17).status_code == 200


# ── Caso 4: identificador inválido y 404 ────────────────────────────────


def test_caso4_identificador_invalido_responde_400(cliente: TestClient) -> None:
    respuesta = consultar(cliente, "abc")

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "El identificador del destino no es válido", "BAD_REQUEST"
    )


@pytest.mark.parametrize("id_destino", [9999, 16])
def test_destino_inexistente_o_inactivo_responde_404(cliente: TestClient, id_destino) -> None:
    respuesta = consultar(cliente, id_destino)

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error(
        "No existe un destino activo con el identificador indicado", "NOT_FOUND"
    )


# ── Caso 5: falla de base de datos y de API_GoogleMaps ──────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryDestinoRepository):
        def obtener_por_id(self, id_destino):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_destinos] = proveer(RepositorioCaido())
    respuesta = consultar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible consultar el mapa del destino", "SERVICE_UNAVAILABLE"
    )


def test_google_maps_caido_responde_503(cliente: TestClient) -> None:
    app.dependency_overrides[obtener_proveedor_mapa_destino] = proveer(MapasCaidos())
    respuesta = consultar(cliente)

    assert respuesta.status_code == 503
    assert respuesta.json()["message"] == (
        "No fue posible consultar el mapa del destino: el proveedor de mapas no responde"
    )


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_o_token_invalido_responde_401(cliente: TestClient) -> None:
    assert cliente.get(ruta(15)).status_code == 401
    assert cliente.get(ruta(15), headers={"Authorization": "Bearer x"}).status_code == 401


# ── Integración con HU-12 y los datos demo ──────────────────────────────


def test_mapa_tras_registrar_coordenadas_en_hu12() -> None:
    app.dependency_overrides.clear()
    obtener_repositorio_destinos.cache_clear()
    try:
        with TestClient(app) as test_client:
            app.dependency_overrides[obtener_proveedor_mapa_destino] = proveer(MapaDestinoLocal())
            antes = test_client.get(ruta(15), headers=encabezados()).json()
            assert (antes["success"], antes["data"]["url_mapa"]) == (False, None)

            registrada = test_client.put(
                "/api/v1/geo/destinos/15/coordenadas",
                headers=encabezados("Administrador"),
                json={"latitud": 4.6372, "longitud": -75.5712},
            )
            assert registrada.status_code == 200

            despues = test_client.get(ruta(15), headers=encabezados()).json()
            assert despues["success"] is True
            assert despues["data"]["coordenadas"] == {"latitud": 4.6372, "longitud": -75.5712}
            assert despues["data"]["url_mapa"] == "https://www.google.com/maps?q=4.6372,-75.5712"
    finally:
        app.dependency_overrides.clear()
        obtener_repositorio_destinos.cache_clear()


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_destino}")]["get"]

    assert set(operacion["responses"]) == {"200", "400", "401", "404", "503"}
    assert "API_GoogleMaps" in operacion["description"]
    ejemplos = operacion["responses"]["200"]["content"]["application/json"]["examples"]
    exito = ejemplos["con_coordenadas"]["value"]
    assert exito["data"]["coordenadas"] == {"latitud": 4.6372, "longitud": -75.5712}
    sin = ejemplos["sin_coordenadas"]["value"]
    assert (sin["success"], sin["message"], sin["data"]["url_mapa"]) == (
        False, "El destino no tiene coordenadas registradas", None,
    )
