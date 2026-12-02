from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.destinos import obtener_proveedor_mapa_destino
from app.api.dependencies.paquetes import obtener_repositorio_vinculos_transporte
from app.api.dependencies.reservas import obtener_repositorio_reservas
from app.api.dependencies.transporte_rutas import obtener_repositorio_rutas
from app.domain.entities.reserva import Reserva
from app.domain.entities.ruta_transporte import ParadaRuta, RutaTransporte
from app.domain.entities.vinculo_transporte import VinculoTransporte
from app.domain.exceptions.mapa_destino import ProveedorMapaDestinoNoDisponibleError
from app.domain.interfaces.mapa_destino import ProveedorMapaDestino
from app.main import app
from app.repositories.adapters.google_maps_mapa_destino import MapaDestinoLocal
from app.repositories.adapters.in_memory_reserva_repository import InMemoryReservaRepository
from app.repositories.adapters.in_memory_ruta_transporte_repository import (
    InMemoryRutaTransporteRepository,
)
from app.repositories.adapters.in_memory_vinculo_transporte_repository import (
    InMemoryVinculoTransporteRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt


CLIENTE = 5


def ruta(id_reserva) -> str:
    return f"/api/v1/transporte/reservas/{id_reserva}/abordaje"


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(id_usuario: int = CLIENTE, rol: str = "Cliente") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(id_usuario, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


class MapasCaidos(ProveedorMapaDestino):
    def generar_url_mapa(self, latitud, longitud):
        raise ProveedorMapaDestinoNoDisponibleError()


@pytest.fixture
def cliente():
    """Precondición: la reserva 9001 es del cliente y su ruta tiene punto de abordaje."""
    reservas = InMemoryReservaRepository()
    reservas.crear_si_no_existe(Reserva(9001, CLIENTE, 301))
    reservas.crear_si_no_existe(Reserva(9004, 6, 301))
    rutas = InMemoryRutaTransporteRepository()
    rutas.crear_si_no_existe(RutaTransporte(44, "Armenia - Salento", paradas=(
        ParadaRuta(1, "Terminal de Armenia", 4.5339, -75.6811, "ORIGEN", "07:00", es_punto_abordaje=True),
        ParadaRuta(2, "Reserva Natural Demo", 4.6372, -75.5712, "ATRACTIVO", "07:45"),
    )))
    vinculos = InMemoryVinculoTransporteRepository()
    vinculos.crear(VinculoTransporte(0, 301, 44, 18, date(2027, 2, 5), date(2027, 2, 8)))
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_reservas] = proveer(reservas)
    app.dependency_overrides[obtener_repositorio_rutas] = proveer(rutas)
    app.dependency_overrides[obtener_repositorio_vinculos_transporte] = proveer(vinculos)
    app.dependency_overrides[obtener_proveedor_mapa_destino] = proveer(MapaDestinoLocal())
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def consultar(cliente: TestClient, id_reserva=9001, **encabezado):
    return cliente.get(ruta(id_reserva), headers=encabezados(**encabezado))


# ── Caso 1 y Caso 3: punto de abordaje y estructura ─────────────────────


def test_caso1_punto_de_abordaje_de_una_reserva(cliente: TestClient) -> None:
    respuesta = consultar(cliente)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Consulta del punto de abordaje exitosa",
        "errorCode": None,
        "data": {
            "id_reserva": 9001,
            "nombre_punto": "Terminal de Armenia",
            "latitud": 4.5339,
            "longitud": -75.6811,
            "fecha_abordaje": "2027-02-05",
            "hora_abordaje": "07:00",
            "url_mapa": "https://www.google.com/maps?q=4.5339,-75.6811",
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = consultar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_reserva", "nombre_punto", "latitud", "longitud", "fecha_abordaje", "hora_abordaje", "url_mapa"}
    assert isinstance(data["id_reserva"], int)
    assert isinstance(data["latitud"], float) and isinstance(data["longitud"], float)
    for campo in ("nombre_punto", "hora_abordaje", "url_mapa"):
        assert isinstance(data[campo], str), campo
    assert date.fromisoformat(data["fecha_abordaje"]).isoformat() == data["fecha_abordaje"]
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


# ── Caso 2: reserva inexistente o ajena ─────────────────────────────────


@pytest.mark.parametrize("id_reserva", [9999, 9004])
def test_caso2_reserva_inexistente_o_ajena(cliente: TestClient, id_reserva) -> None:
    respuesta = consultar(cliente, id_reserva)

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error(
        "No existe una reserva del cliente con el identificador indicado", "NOT_FOUND"
    )


# ── Caso 4: identificador inválido ──────────────────────────────────────


def test_caso4_identificador_invalido_responde_400(cliente: TestClient) -> None:
    respuesta = consultar(cliente, "abc")

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error("El identificador de la reserva no es válido", "BAD_REQUEST")


# ── Caso 5: falla de base de datos y de API_GoogleMaps ──────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryReservaRepository):
        def obtener_por_id(self, id_reserva):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_reservas] = proveer(RepositorioCaido())
    respuesta = consultar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible consultar el punto de abordaje", "SERVICE_UNAVAILABLE"
    )


def test_api_google_maps_caida_responde_503(cliente: TestClient) -> None:
    app.dependency_overrides[obtener_proveedor_mapa_destino] = proveer(MapasCaidos())
    respuesta = consultar(cliente)

    assert respuesta.status_code == 503
    assert respuesta.json()["message"] == (
        "No fue posible consultar el punto de abordaje: el proveedor de mapas no responde"
    )


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_o_token_invalido_responde_401(cliente: TestClient) -> None:
    assert cliente.get(ruta(9001)).status_code == 401
    assert cliente.get(ruta(9001), headers={"Authorization": "Bearer x"}).status_code == 401


# ── Con los datos demo y el login real ──────────────────────────────────


def test_cliente_demo_con_login_real() -> None:
    app.dependency_overrides.clear()
    for cache in (obtener_repositorio_reservas, obtener_repositorio_vinculos_transporte):
        cache.cache_clear()
    try:
        with TestClient(app) as c:
            app.dependency_overrides[obtener_proveedor_mapa_destino] = proveer(MapaDestinoLocal())
            token = c.post("/api/v1/auth/login", json={"correo": "cliente.activo@correo.com", "password": "Viaje2026"}).json()["data"]["token"]
            h = {"Authorization": f"Bearer {token}"}

            data = c.get(ruta(9001), headers=h).json()["data"]
            assert (data["nombre_punto"], data["hora_abordaje"], data["fecha_abordaje"]) == ("Terminal de Armenia", "07:00", "2027-04-09")
            assert c.get(ruta(9003), headers=h).json()["message"] == "La reserva está cancelada; no tiene punto de abordaje"
    finally:
        app.dependency_overrides.clear()
        for cache in (obtener_repositorio_reservas, obtener_repositorio_vinculos_transporte):
            cache.cache_clear()


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_reserva}")]["get"]

    assert set(operacion["responses"]) == {"200", "400", "401", "404", "503"}
    assert "API_GoogleMaps" in operacion["description"]
    exito = operacion["responses"]["200"]["content"]["application/json"]["example"]
    assert (exito["data"]["nombre_punto"], exito["data"]["hora_abordaje"]) == ("Terminal de Armenia", "07:00")
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "El identificador de la reserva no es válido"
