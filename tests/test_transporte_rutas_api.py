import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.transporte_rutas import (
    obtener_proveedor_mapas,
    obtener_repositorio_rutas,
)
from app.api.dependencies.usuarios import obtener_repositorio_usuarios
from app.domain.entities.ruta_transporte import ParadaRuta, RutaTransporte
from app.domain.exceptions.mapa_ruta import ProveedorMapasNoDisponibleError
from app.domain.interfaces.ruta_transporte import ProveedorMapas
from app.main import app
from app.repositories.adapters.estimador_local_proveedor_mapas import (
    EstimadorLocalProveedorMapas,
)
from app.repositories.adapters.in_memory_ruta_transporte_repository import (
    InMemoryRutaTransporteRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt
from app.services.use_cases.cargar_rutas_transporte import (
    CORREO_CONDUCTOR_DEMO,
    CORREO_CONDUCTOR_OTRO,
)


def ruta_mapa(id_ruta) -> str:
    return f"/api/v1/transporte/rutas/{id_ruta}/mapa"


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(correo: str = CORREO_CONDUCTOR_DEMO, rol: str = "Conductor") -> dict:
    usuario = obtener_repositorio_usuarios().buscar_por_correo(correo)
    return {"Authorization": f"Bearer {crear_token_jwt(usuario.id, rol)}"}


@pytest.fixture
def cliente():
    app.dependency_overrides.clear()
    # Las pruebas no dependen de que exista GOOGLE_MAPS_API_KEY.
    app.dependency_overrides[obtener_proveedor_mapas] = EstimadorLocalProveedorMapas
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def consultar(cliente: TestClient, id_ruta=44, **kwargs):
    return cliente.get(ruta_mapa(id_ruta), headers=kwargs.pop("headers", encabezados()))


# ── Caso 1 y Caso 3: mapa de una ruta asignada ──────────────────────────


def test_caso1_mapa_de_una_ruta_asignada(cliente: TestClient) -> None:
    respuesta = consultar(cliente)

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["success"] is True
    assert cuerpo["message"] == "Consulta del mapa de la ruta exitosa"
    assert cuerpo["errorCode"] is None
    assert cuerpo["data"]["puntos"] == [
        {"orden": 1, "nombre": "Terminal de Armenia", "latitud": 4.5339, "longitud": -75.6811},
        {"orden": 2, "nombre": "Reserva Natural Demo", "latitud": 4.6372, "longitud": -75.5712},
    ]
    assert cuerpo["data"]["url_mapa"].startswith("https://www.google.com/maps/dir/")


def test_caso3_estructura_exacta_de_la_respuesta(cliente: TestClient) -> None:
    cuerpo = consultar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    tipos = {
        "id_ruta": int,
        "nombre": str,
        "distancia_km": float,
        "duracion_estimada_min": int,
        "puntos": list,
        "url_mapa": str,
    }
    assert set(cuerpo["data"]) == set(tipos)
    for campo, tipo in tipos.items():
        assert isinstance(cuerpo["data"][campo], tipo), campo
    for punto in cuerpo["data"]["puntos"]:
        assert set(punto) == {"orden", "nombre", "latitud", "longitud"}
        assert isinstance(punto["orden"], int) and isinstance(punto["nombre"], str)
        assert isinstance(punto["latitud"], float) and isinstance(punto["longitud"], float)
    assert isinstance(cuerpo["message"], str)
    assert cuerpo["success"] is True


def test_respuesta_no_expone_la_llave_del_proveedor(cliente: TestClient) -> None:
    assert "key" not in consultar(cliente).text.casefold()


# ── Caso 2: ruta inexistente ────────────────────────────────────────────


def test_caso2_ruta_inexistente_responde_404(cliente: TestClient) -> None:
    respuesta = consultar(cliente, 9999)

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "No existe una ruta con el identificador indicado",
        "errorCode": "NOT_FOUND",
        "data": None,
    }


# ── Caso 4: identificador con formato inválido ──────────────────────────


@pytest.mark.parametrize("id_ruta", ["abc", "0", "-1", "4.4"])
def test_caso4_identificador_invalido_responde_400(cliente: TestClient, id_ruta) -> None:
    respuesta = consultar(cliente, id_ruta)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "El identificador de la ruta no es válido",
        "errorCode": "BAD_REQUEST",
        "data": None,
    }


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryRutaTransporteRepository):
        def obtener_por_id(self, id_ruta):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_rutas] = RepositorioCaido
    respuesta = consultar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "No fue posible consultar el mapa de la ruta",
        "errorCode": "SERVICE_UNAVAILABLE",
        "data": None,
    }


# ── Caída de API_GoogleMaps ─────────────────────────────────────────────


def test_proveedor_de_mapas_caido_responde_503(cliente: TestClient) -> None:
    class MapasCaidos(ProveedorMapas):
        def trazar_ruta(self, paradas):
            raise ProveedorMapasNoDisponibleError()

    app.dependency_overrides[obtener_proveedor_mapas] = MapasCaidos
    respuesta = consultar(cliente)

    assert respuesta.status_code == 503
    assert respuesta.json()["errorCode"] == "SERVICE_UNAVAILABLE"
    assert respuesta.json()["message"] == (
        "No fue posible consultar el mapa de la ruta: el proveedor de mapas no responde"
    )


# ── Ruta sin paradas suficientes ────────────────────────────────────────


def test_ruta_con_menos_de_dos_paradas_con_coordenadas_responde_409(
    cliente: TestClient,
) -> None:
    repo = InMemoryRutaTransporteRepository()
    repo.crear_si_no_existe(
        RutaTransporte(50, "Incompleta", id_vehiculo=1, paradas=(ParadaRuta(1, "A", 4.5, -75.6),))
    )
    app.dependency_overrides[obtener_repositorio_rutas] = lambda: repo
    respuesta = consultar(cliente, 50)

    assert respuesta.status_code == 409
    assert respuesta.json()["errorCode"] == "CONFLICT"


# ── Seguridad: 401 y 403 ────────────────────────────────────────────────


def test_sin_token_o_token_invalido_responde_401(cliente: TestClient) -> None:
    assert cliente.get(ruta_mapa(44)).status_code == 401
    assert consultar(cliente, headers={"Authorization": "Bearer invalido"}).status_code == 401


@pytest.mark.parametrize("rol", ["Administrador", "Cliente"])
def test_rol_distinto_de_conductor_responde_403(cliente: TestClient, rol) -> None:
    respuesta = consultar(cliente, headers=encabezados(rol=rol))

    assert respuesta.status_code == 403
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "Solo un usuario con rol Conductor puede consultar el mapa de la ruta",
        "errorCode": "FORBIDDEN",
        "data": None,
    }


def test_ruta_de_otro_conductor_responde_403(cliente: TestClient) -> None:
    respuesta = consultar(cliente, 44, headers=encabezados(CORREO_CONDUCTOR_OTRO))

    assert respuesta.status_code == 403
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "La ruta no está asignada a un vehículo del conductor autenticado",
        "errorCode": "FORBIDDEN",
        "data": None,
    }
    # El otro conductor sí ve su propia ruta.
    assert consultar(cliente, 45, headers=encabezados(CORREO_CONDUCTOR_OTRO)).status_code == 200


def test_conductor_demo_puede_iniciar_sesion(cliente: TestClient) -> None:
    respuesta = cliente.post(
        "/api/v1/auth/login",
        json={"email": CORREO_CONDUCTOR_DEMO, "password": "Viaje2026"},
    )
    assert respuesta.status_code == 200


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta_mapa("{id_ruta}")]["get"]

    assert set(operacion["responses"]) == {"200", "400", "401", "403", "404", "409", "503"}
    assert "API_GoogleMaps" in operacion["description"]
    ejemplo_200 = operacion["responses"]["200"]["content"]["application/json"]["example"]
    assert ejemplo_200["message"] == "Consulta del mapa de la ruta exitosa"
    assert ejemplo_200["data"]["distancia_km"] == 24.8
    ejemplo_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert ejemplo_400["message"] == "El identificador de la ruta no es válido"
    assert ejemplo_400["errorCode"] == "BAD_REQUEST"
