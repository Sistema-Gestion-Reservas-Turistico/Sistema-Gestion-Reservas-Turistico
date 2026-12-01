import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.alojamientos import obtener_repositorio_alojamientos
from app.domain.entities.alojamiento import Alojamiento, HabitacionAlojamiento
from app.main import app
from app.repositories.adapters.in_memory_alojamiento_repository import (
    InMemoryAlojamientoRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt


HABITACIONES = (HabitacionAlojamiento("DOBLE", 10, 2, 150000.0),)


def ruta(id_alojamiento) -> str:
    return f"/api/v1/alojamiento/catalogo/{id_alojamiento}/servicios"


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Cliente") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(101, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


@pytest.fixture
def alojamientos() -> InMemoryAlojamientoRepository:
    """Precondiciones: el 27 con tres servicios; el 28 sin servicios."""
    repo = InMemoryAlojamientoRepository()
    repo.crear_si_no_existe(Alojamiento(27, "Hotel 27", "Calle 1", 63001, HABITACIONES, servicios=("WIFI", "PISCINA", "DESAYUNO")))
    repo.crear_si_no_existe(Alojamiento(28, "Hotel 28", "Calle 2", 63001, HABITACIONES))
    repo.crear_si_no_existe(Alojamiento(29, "Inactivo", "Calle 3", 63001, HABITACIONES, servicios=("WIFI",), estado="INACTIVO"))
    return repo


@pytest.fixture
def cliente(alojamientos):
    app.dependency_overrides.clear()
    # SERVICIO_ALOJAMIENTO son los parámetros sembrados al arrancar.
    app.dependency_overrides[obtener_repositorio_alojamientos] = proveer(alojamientos)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def consultar(cliente: TestClient, id_alojamiento=27, rol="Cliente"):
    return cliente.get(ruta(id_alojamiento), headers=encabezados(rol))


# ── Caso 1 y Caso 3: servicios del hotel y estructura ───────────────────


def test_caso1_servicios_de_un_hotel(cliente: TestClient) -> None:
    respuesta = consultar(cliente)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Consulta de servicios exitosa",
        "errorCode": None,
        "data": {
            "id_alojamiento": 27,
            "total": 3,
            "servicios": [
                {"codigo": "DESAYUNO", "nombre": "Desayuno incluido", "icono": "cafe"},
                {"codigo": "PISCINA", "nombre": "Piscina", "icono": "piscina"},
                {"codigo": "WIFI", "nombre": "Wi-Fi gratuito", "icono": "wifi"},
            ],
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = consultar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_alojamiento", "total", "servicios"}
    assert isinstance(data["id_alojamiento"], int) and isinstance(data["total"], int)
    for servicio in data["servicios"]:
        assert set(servicio) == {"codigo", "nombre", "icono"}
        assert all(isinstance(v, str) for v in servicio.values())
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


@pytest.mark.parametrize("rol", ["Cliente", "Administrador", "Conductor"])
def test_cualquier_rol_autenticado_puede_consultar(cliente: TestClient, rol) -> None:
    assert consultar(cliente, rol=rol).status_code == 200


# ── Caso 2: alojamiento sin servicios ───────────────────────────────────


def test_caso2_alojamiento_sin_servicios(cliente: TestClient) -> None:
    respuesta = consultar(cliente, 28)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "El alojamiento no tiene servicios registrados",
        "errorCode": "NO_RESULTS",
        "data": {"id_alojamiento": 28, "total": 0, "servicios": []},
    }


# ── Caso 4: identificador inválido y 404 ────────────────────────────────


def test_caso4_identificador_invalido_responde_400(cliente: TestClient) -> None:
    respuesta = consultar(cliente, "abc")

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "El identificador del alojamiento no es válido", "BAD_REQUEST"
    )


@pytest.mark.parametrize("id_alojamiento", [9999, 29])
def test_alojamiento_inexistente_o_inactivo_responde_404(cliente: TestClient, id_alojamiento) -> None:
    respuesta = consultar(cliente, id_alojamiento)

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error(
        "No existe un alojamiento activo con el identificador indicado", "NOT_FOUND"
    )


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryAlojamientoRepository):
        def obtener_por_id(self, id_alojamiento):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_alojamientos] = proveer(RepositorioCaido())
    respuesta = consultar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible consultar los servicios del alojamiento", "SERVICE_UNAVAILABLE"
    )


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_o_token_invalido_responde_401(cliente: TestClient) -> None:
    assert cliente.get(ruta(27)).status_code == 401
    assert cliente.get(ruta(27), headers={"Authorization": "Bearer x"}).status_code == 401


# ── Con los datos demo y un hotel registrado en NEW-02 ──────────────────


def test_flujo_con_datos_demo_y_new02() -> None:
    app.dependency_overrides.clear()
    obtener_repositorio_alojamientos.cache_clear()
    try:
        with TestClient(app) as test_client:
            h = encabezados()
            assert test_client.get(ruta(27), headers=h).json()["data"]["total"] == 3
            assert test_client.get(ruta(28), headers=h).json()["success"] is False

            nuevo = test_client.post(
                "/api/v1/alojamiento/admin",
                headers=encabezados("Administrador"),
                json={
                    "nombre": "Hotel Nuevo",
                    "direccion": "Calle 5",
                    "id_municipio": 63001,
                    "servicios": ["gimnasio", "SAUNA"],
                    "habitaciones": [
                        {"tipo_habitacion": "DOBLE", "cantidad": 5, "capacidad_personas": 2, "precio_noche": 100000},
                    ],
                },
            ).json()["data"]
            assert nuevo["id_alojamiento"] == 1  # NEW-02 no pisa los demo 27 y 28

            servicios = test_client.get(ruta(1), headers=h).json()["data"]["servicios"]
            assert servicios == [
                {"codigo": "GIMNASIO", "nombre": "Gimnasio", "icono": "gimnasio"},
                {"codigo": "SAUNA", "nombre": "Sauna", "icono": "check"},
            ]
    finally:
        obtener_repositorio_alojamientos.cache_clear()


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_alojamiento}")]["get"]

    assert set(operacion["responses"]) == {"200", "400", "401", "404", "503"}
    assert any(p["name"] == "id_alojamiento" and p["in"] == "path" for p in operacion["parameters"])
    ejemplos = operacion["responses"]["200"]["content"]["application/json"]["examples"]
    assert [s["codigo"] for s in ejemplos["con_servicios"]["value"]["data"]["servicios"]] == [
        "DESAYUNO", "PISCINA", "WIFI",
    ]
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "El identificador del alojamiento no es válido"
