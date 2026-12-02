import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.alojamientos import obtener_repositorio_alojamientos
from app.api.dependencies.destinos import obtener_repositorio_territorios
from app.domain.entities.alojamiento import Alojamiento, HabitacionAlojamiento
from app.domain.entities.municipio import MunicipioTerritorial
from app.main import app
from app.repositories.adapters.in_memory_alojamiento_repository import (
    InMemoryAlojamientoRepository,
)
from app.repositories.adapters.in_memory_territorio_repository import (
    InMemoryTerritorioRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt


RUTA = "/api/v1/alojamiento/catalogo"


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Cliente") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(101, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


def hotel(id_alojamiento, nombre, id_municipio, precios, imagen) -> Alojamiento:
    habitaciones = tuple(HabitacionAlojamiento(f"T{i}", 2, 2, p) for i, p in enumerate(precios))
    return Alojamiento(id_alojamiento, nombre, "Calle 1", id_municipio, habitaciones, imagenes=(imagen,))


@pytest.fixture
def cliente():
    """Precondición: dos alojamientos activos en Armenia (63001); Calarcá inhabilitado."""
    alojamientos = InMemoryAlojamientoRepository()
    alojamientos.crear_si_no_existe(hotel(27, "Hotel Aliado Central", 63001, (240000.0, 180000.0), "https://cdn.example.com/hoteles/27/principal.jpg"))
    alojamientos.crear_si_no_existe(hotel(31, "Hostal del Café", 63001, (120000.0,), "https://cdn.example.com/hoteles/31/principal.jpg"))
    alojamientos.crear_si_no_existe(hotel(40, "Cabañas Salento", 63690, (90000.0,), "https://cdn.example.com/hoteles/40.jpg"))
    territorios = InMemoryTerritorioRepository()
    territorios.crear_municipio_si_no_existe(MunicipioTerritorial(63001, 4.50, 4.57, -75.72, -75.64, "Armenia", 63))
    territorios.crear_municipio_si_no_existe(MunicipioTerritorial(63690, 4.55, 4.72, -75.66, -75.46, "Salento", 63))
    territorios.crear_municipio_si_no_existe(MunicipioTerritorial(63130, 4.48, 4.57, -75.72, -75.60, "Calarcá", 63, habilitado=False))
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_alojamientos] = proveer(alojamientos)
    app.dependency_overrides[obtener_repositorio_territorios] = proveer(territorios)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def listar(cliente: TestClient, rol: str = "Cliente", **parametros):
    return cliente.get(RUTA, params=parametros, headers=encabezados(rol))


# ── Caso 1 y Caso 3: listado de un municipio y estructura ───────────────


def test_caso1_listado_de_un_municipio(cliente: TestClient) -> None:
    respuesta = listar(cliente, id_municipio=63001)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Consulta de alojamientos exitosa",
        "errorCode": None,
        "data": {
            "id_municipio": 63001,
            "pagina": 1,
            "total": 2,
            "alojamientos": [
                {"id_alojamiento": 27, "nombre": "Hotel Aliado Central", "municipio": "Armenia", "precio_desde": 180000, "imagen_url": "https://cdn.example.com/hoteles/27/principal.jpg"},
                {"id_alojamiento": 31, "nombre": "Hostal del Café", "municipio": "Armenia", "precio_desde": 120000, "imagen_url": "https://cdn.example.com/hoteles/31/principal.jpg"},
            ],
        },
    }


def test_caso1_solo_armenia_y_total_igual_a_lo_retornado(cliente: TestClient) -> None:
    data = listar(cliente, id_municipio=63001).json()["data"]
    assert all(a["municipio"] == "Armenia" for a in data["alojamientos"])
    assert data["total"] == len(data["alojamientos"])


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = listar(cliente, id_municipio=63001).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_municipio", "pagina", "total", "alojamientos"}
    for campo in ("id_municipio", "pagina", "total"):
        assert isinstance(data[campo], int), campo
    for alojamiento in data["alojamientos"]:
        assert set(alojamiento) == {"id_alojamiento", "nombre", "municipio", "precio_desde", "imagen_url"}
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


def test_sin_municipio_y_paginado(cliente: TestClient) -> None:
    todos = listar(cliente).json()["data"]
    assert (todos["id_municipio"], todos["total"]) == (None, 3)
    segunda = listar(cliente, pagina=2, tamano=2).json()["data"]
    assert ([a["id_alojamiento"] for a in segunda["alojamientos"]], segunda["pagina"], segunda["total"]) == ([40], 2, 3)


@pytest.mark.parametrize("rol", ["Cliente", "Administrador", "Conductor"])
def test_cualquier_rol_autenticado_puede_consultar(cliente: TestClient, rol) -> None:
    assert listar(cliente, rol).status_code == 200


# ── Caso 2: municipio sin alojamientos ──────────────────────────────────


def test_caso2_municipio_sin_alojamientos(cliente: TestClient) -> None:
    respuesta = listar(cliente, id_municipio=63130)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "No existen alojamientos disponibles para los criterios indicados",
        "errorCode": "NO_RESULTS",
        "data": {"id_municipio": 63130, "pagina": 1, "total": 0, "alojamientos": []},
    }


# ── Caso 4: página inválida y demás 400 ─────────────────────────────────


def test_caso4_pagina_invalida_responde_400(cliente: TestClient) -> None:
    respuesta = listar(cliente, pagina=0)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "El parámetro pagina debe ser un entero mayor a 0", "BAD_REQUEST"
    )


@pytest.mark.parametrize(
    ("parametros", "mensaje"),
    [
        ({"tamano": 0}, "El parámetro tamano debe ser un entero mayor a 0"),
        ({"pagina": "dos"}, "El parámetro pagina debe ser un entero mayor a 0"),
        ({"id_municipio": "abc"}, "El parámetro id_municipio debe ser un entero positivo"),
    ],
)
def test_otros_parametros_invalidos(cliente: TestClient, parametros, mensaje) -> None:
    respuesta = listar(cliente, **parametros)
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, mensaje)


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryAlojamientoRepository):
        def listar_activos(self):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_alojamientos] = proveer(RepositorioCaido())
    respuesta = listar(cliente, id_municipio=63001)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible consultar los alojamientos", "SERVICE_UNAVAILABLE"
    )


# ── Seguridad y convivencia con las rutas por id ────────────────────────


def test_sin_token_o_token_invalido_responde_401(cliente: TestClient) -> None:
    assert cliente.get(RUTA).status_code == 401
    assert cliente.get(RUTA, headers={"Authorization": "Bearer x"}).status_code == 401


def test_no_choca_con_las_rutas_del_catalogo_por_id(cliente: TestClient) -> None:
    assert cliente.get(f"{RUTA}/27/habitaciones", headers=encabezados()).status_code == 200


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][RUTA]["get"]

    assert set(operacion["responses"]) == {"200", "400", "401", "503"}
    parametros = {p["name"]: p for p in operacion["parameters"]}
    assert {"id_municipio", "pagina", "tamano"} <= set(parametros)
    assert not any(parametros[n]["required"] for n in ("id_municipio", "pagina", "tamano"))
    ejemplos = operacion["responses"]["200"]["content"]["application/json"]["examples"]
    assert len(ejemplos["con_resultados"]["value"]["data"]["alojamientos"]) == 2
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "El parámetro pagina debe ser un entero mayor a 0"
