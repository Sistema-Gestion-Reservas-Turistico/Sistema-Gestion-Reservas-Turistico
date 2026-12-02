import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.huespedes import obtener_repositorio_huespedes, obtener_repositorio_tours
from app.domain.entities.huesped import LIMPIEZA_EN_LIMPIEZA, OCUPACION_OCUPADA, Habitacion, Huesped
from app.domain.entities.tour import Tour
from app.main import app
from app.repositories.adapters.in_memory_huesped_repository import InMemoryHuespedRepository
from app.repositories.adapters.in_memory_tour_repository import InMemoryTourRepository
from app.services.security.jwt_tokens import crear_token_jwt


GUIA = 5


def ruta(id_tour) -> str:
    return f"/api/v1/alojamiento/tours/{id_tour}/habitaciones"


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(id_usuario: int = GUIA, rol: str = "Guía") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(id_usuario, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


@pytest.fixture
def cliente():
    """Precondición: el tour 801 es del guía y tiene dos habitaciones; el 802 no tiene."""
    huespedes = InMemoryHuespedRepository()
    huespedes.crear_habitacion_si_no_existe(Habitacion(101, 27, "101", "DOBLE", 2, ocupacion=OCUPACION_OCUPADA))
    huespedes.crear_habitacion_si_no_existe(Habitacion(102, 27, "102", "DOBLE", 2, limpieza=LIMPIEZA_EN_LIMPIEZA))
    huespedes.crear_si_no_existe(
        Huesped(7001, "Ana Gómez", 301, GUIA, id_habitacion=101, personas=2, acompanantes=("Luis Díaz",))
    )
    tours = InMemoryTourRepository()
    tours.crear_si_no_existe(Tour(801, 301, GUIA, 27, habitaciones=(101, 102)))
    tours.crear_si_no_existe(Tour(802, 302, GUIA, 27))
    tours.crear_si_no_existe(Tour(803, 303, 77, 27, habitaciones=(101,)))
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_huespedes] = proveer(huespedes)
    app.dependency_overrides[obtener_repositorio_tours] = proveer(tours)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def consultar(cliente: TestClient, id_tour=801, **kwargs):
    return cliente.get(ruta(id_tour), headers=encabezados(**kwargs))


# ── Caso 1 y Caso 3 ─────────────────────────────────────────────────────


def test_caso1_estado_de_las_habitaciones_del_grupo(cliente: TestClient) -> None:
    respuesta = consultar(cliente)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Consulta de habitaciones del tour exitosa",
        "errorCode": None,
        "data": {
            "id_tour": 801,
            "id_alojamiento": 27,
            "total": 2,
            "habitaciones": [
                {
                    "numero": "101",
                    "tipo_habitacion": "DOBLE",
                    "estado_ocupacion": "OCUPADA",
                    "estado_limpieza": "LIMPIA",
                    "huespedes": ["Ana Gómez", "Luis Díaz"],
                },
                {
                    "numero": "102",
                    "tipo_habitacion": "DOBLE",
                    "estado_ocupacion": "LIBRE",
                    "estado_limpieza": "EN_LIMPIEZA",
                    "huespedes": [],
                },
            ],
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = consultar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_tour", "id_alojamiento", "total", "habitaciones"}
    for campo in ("id_tour", "id_alojamiento", "total"):
        assert isinstance(data[campo], int), campo
    for habitacion in data["habitaciones"]:
        assert set(habitacion) == {"numero", "tipo_habitacion", "estado_ocupacion", "estado_limpieza", "huespedes"}
        assert habitacion["estado_ocupacion"] in ("LIBRE", "OCUPADA")
        assert habitacion["estado_limpieza"] in ("LIMPIA", "EN_LIMPIEZA", "FUERA_DE_SERVICIO")
        assert all(isinstance(nombre, str) for nombre in habitacion["huespedes"])
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


def test_tour_sin_habitaciones_responde_200_sin_exito(cliente: TestClient) -> None:
    respuesta = consultar(cliente, 802)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "El tour no tiene habitaciones asignadas",
        "errorCode": "NO_RESULTS",
        "data": {"id_tour": 802, "id_alojamiento": 27, "total": 0, "habitaciones": []},
    }


# ── Caso 2: inexistente o ajeno ─────────────────────────────────────────


@pytest.mark.parametrize("id_tour", [9999, 803])
def test_caso2_tour_inexistente_o_ajeno(cliente: TestClient, id_tour) -> None:
    respuesta = consultar(cliente, id_tour)

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error(
        "No existe un tour asignado al guía con el identificador indicado", "NOT_FOUND"
    )


# ── Caso 4 ──────────────────────────────────────────────────────────────


def test_caso4_identificador_invalido(cliente: TestClient) -> None:
    respuesta = consultar(cliente, "abc")

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error("El identificador del tour no es válido", "BAD_REQUEST")


# ── Caso 5 ──────────────────────────────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryTourRepository):
        def obtener(self, id_tour):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_tours] = proveer(RepositorioCaido())
    respuesta = consultar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible consultar las habitaciones del tour", "SERVICE_UNAVAILABLE"
    )


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.get(ruta(801)).status_code == 401


@pytest.mark.parametrize("rol", ["Cliente", "Conductor", "Administrador"])
def test_rol_distinto_de_guia_responde_403(cliente: TestClient, rol) -> None:
    respuesta = consultar(cliente, rol=rol)

    assert respuesta.status_code == 403
    assert respuesta.json()["message"] == "Solo un usuario con rol Guía puede consultar las habitaciones del tour"


# ── Con los datos de demostración ───────────────────────────────────────


def test_demo_tours_del_guia() -> None:
    app.dependency_overrides.clear()
    obtener_repositorio_huespedes.cache_clear()
    obtener_repositorio_tours.cache_clear()
    with TestClient(app) as c:
        token = c.post(
            "/api/v1/auth/login", json={"correo": "guia.demo@correo.com", "password": "Viaje2026"}
        ).json()["data"]["token"]
        auth = {"Authorization": f"Bearer {token}"}
        tour_801 = c.get(ruta(801), headers=auth).json()
        tour_802 = c.get(ruta(802), headers=auth).json()
    obtener_repositorio_huespedes.cache_clear()
    obtener_repositorio_tours.cache_clear()

    assert [(h["numero"], h["estado_ocupacion"], h["estado_limpieza"], h["huespedes"]) for h in tour_801["data"]["habitaciones"]] == [
        ("101", "OCUPADA", "LIMPIA", ["Laura Gómez", "Andrés Gómez"]),
        ("206", "LIBRE", "EN_LIMPIEZA", []),
    ]
    assert (tour_802["success"], tour_802["data"]["total"]) == (False, 0)


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_tour}")]["get"]

    assert set(operacion["responses"]) == {"200", "400", "401", "403", "404", "503"}
    assert operacion["parameters"][0]["name"] == "id_tour"
    ejemplos = operacion["responses"]["200"]["content"]["application/json"]["examples"]
    assert ejemplos["con_habitaciones"]["value"]["data"]["total"] == 2
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "El identificador del tour no es válido"
