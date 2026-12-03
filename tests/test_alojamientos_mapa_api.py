import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.alojamientos import obtener_repositorio_alojamientos
from app.api.dependencies.destinos import obtener_proveedor_mapa_destino
from app.domain.entities.alojamiento import Alojamiento, HabitacionAlojamiento
from app.domain.exceptions.mapa_destino import ProveedorMapaDestinoNoDisponibleError
from app.domain.interfaces.mapa_destino import ProveedorMapaDestino
from app.main import app
from app.repositories.adapters.in_memory_alojamiento_repository import InMemoryAlojamientoRepository
from app.services.security.jwt_tokens import crear_token_jwt


HABITACIONES = (HabitacionAlojamiento("DOBLE", 10, 2, 180000.0),)


def ruta(id_alojamiento) -> str:
    return f"/api/v1/alojamiento/catalogo/{id_alojamiento}/mapa"


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados() -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(1, 'Cliente')}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


class MapasSimulados(ProveedorMapaDestino):
    def generar_url_mapa(self, latitud, longitud):
        return f"https://maps.example.com/?q={latitud:.4f},{longitud:.4f}"


@pytest.fixture
def cliente():
    """Precondición: el 27 (Armenia) tiene coordenadas; el 28 no; el 29 está inactivo."""
    alojamientos = InMemoryAlojamientoRepository()
    for alojamiento in (
        Alojamiento(27, "Hotel Aliado Central", "Calle 1", 63001, HABITACIONES, latitud=4.535, longitud=-75.6757),
        Alojamiento(28, "Hostal Sin Mapa", "Calle 2", 63001, HABITACIONES),
        Alojamiento(29, "Hotel Inactivo", "Calle 3", 63001, HABITACIONES, latitud=4.5, longitud=-75.6, estado="INACTIVO"),
    ):
        alojamientos.crear_si_no_existe(alojamiento)
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_alojamientos] = proveer(alojamientos)
    app.dependency_overrides[obtener_proveedor_mapa_destino] = proveer(MapasSimulados())
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def consultar(cliente: TestClient, id_alojamiento=27):
    return cliente.get(ruta(id_alojamiento), headers=encabezados())


# ── Caso 1 y Caso 3 ─────────────────────────────────────────────────────


def test_caso1_mapa_de_un_hotel_con_coordenadas(cliente: TestClient) -> None:
    respuesta = consultar(cliente)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Consulta de mapa del alojamiento exitosa",
        "errorCode": None,
        "data": {
            "id_alojamiento": 27,
            "nombre": "Hotel Aliado Central",
            "coordenadas": {"latitud": 4.535, "longitud": -75.6757},
            "url_mapa": "https://maps.example.com/?q=4.5350,-75.6757",
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = consultar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_alojamiento", "nombre", "coordenadas", "url_mapa"}
    assert isinstance(data["id_alojamiento"], int)
    assert isinstance(data["nombre"], str)
    assert set(data["coordenadas"]) == {"latitud", "longitud"}
    assert all(isinstance(v, float) for v in data["coordenadas"].values())
    assert isinstance(data["url_mapa"], str) and data["url_mapa"]
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


# ── Caso 2 ──────────────────────────────────────────────────────────────


def test_caso2_alojamiento_sin_coordenadas(cliente: TestClient) -> None:
    respuesta = consultar(cliente, 28)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "El alojamiento no tiene coordenadas registradas",
        "errorCode": "NO_RESULTS",
        "data": {"id_alojamiento": 28, "nombre": "Hostal Sin Mapa", "coordenadas": None, "url_mapa": None},
    }


# ── Caso 4 y 404 ────────────────────────────────────────────────────────


def test_caso4_identificador_invalido(cliente: TestClient) -> None:
    respuesta = consultar(cliente, "abc")

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error("El identificador del alojamiento no es válido", "BAD_REQUEST")


@pytest.mark.parametrize("id_alojamiento", [9999, 29])
def test_alojamiento_inexistente_o_inactivo_responde_404(cliente: TestClient, id_alojamiento) -> None:
    respuesta = consultar(cliente, id_alojamiento)

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error(
        "No existe un alojamiento activo con el identificador indicado", "NOT_FOUND"
    )


# ── Caso 5 y caída de API_GoogleMaps ────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryAlojamientoRepository):
        def obtener_por_id(self, id_alojamiento):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_alojamientos] = proveer(RepositorioCaido())
    respuesta = consultar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible consultar el mapa del alojamiento", "SERVICE_UNAVAILABLE"
    )


def test_api_google_maps_caida_responde_503(cliente: TestClient) -> None:
    class ProveedorCaido(ProveedorMapaDestino):
        def generar_url_mapa(self, latitud, longitud):
            raise ProveedorMapaDestinoNoDisponibleError()

    app.dependency_overrides[obtener_proveedor_mapa_destino] = proveer(ProveedorCaido())
    respuesta = consultar(cliente)

    assert respuesta.status_code == 503
    assert respuesta.json()["message"] == (
        "No fue posible consultar el mapa del alojamiento: el proveedor de mapas no responde"
    )


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.get(ruta(27)).status_code == 401


# ── Con los datos de demostración ───────────────────────────────────────


def test_demo_hotel_27_con_mapa_y_28_sin_coordenadas() -> None:
    app.dependency_overrides.clear()
    with TestClient(app) as c:
        token = c.post(
            "/api/v1/auth/login", json={"correo": "cliente.activo@correo.com", "password": "Viaje2026"}
        ).json()["data"]["token"]
        auth = {"Authorization": f"Bearer {token}"}
        hotel = c.get(ruta(27), headers=auth).json()
        hostal = c.get(ruta(28), headers=auth).json()

    assert hotel["data"]["coordenadas"] == {"latitud": 4.535, "longitud": -75.6757}
    assert hotel["data"]["url_mapa"]
    assert (hostal["success"], hostal["data"]["coordenadas"]) == (False, None)


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_alojamiento}")]["get"]

    assert set(operacion["responses"]) == {"200", "400", "401", "404", "503"}
    assert "API_GoogleMaps" in operacion["description"]
    ejemplos = operacion["responses"]["200"]["content"]["application/json"]["examples"]
    assert ejemplos["sin_coordenadas"]["value"]["data"]["coordenadas"] is None
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "El identificador del alojamiento no es válido"
