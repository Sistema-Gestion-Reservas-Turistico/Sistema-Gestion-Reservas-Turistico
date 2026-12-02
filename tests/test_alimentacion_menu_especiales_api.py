from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.alimentacion import (
    obtener_caso_programar_menu_especial,
    obtener_repositorio_menus_especiales,
)
from app.domain.entities.alimentacion import ItemMenu, Restaurante
from app.main import app
from app.repositories.adapters.in_memory_menu_especial_repository import InMemoryMenuEspecialRepository
from app.repositories.adapters.in_memory_restaurante_repository import InMemoryRestauranteRepository
from app.services.security.jwt_tokens import crear_token_jwt
from app.services.use_cases.consultar_avisos_destino import hoy_en_colombia
from app.services.use_cases.programar_menu_especial import ProgramarMenuEspecialUseCase


RUTA = "/api/v1/alimentacion/menu/especiales"
HOY = date(2026, 12, 1)
CUERPO = {
    "id_restaurante": 12,
    "nombre": "Menú de temporada alta",
    "fecha_inicio": "2026-12-15",
    "fecha_fin": "2027-01-10",
    "items": [{"id_item": 1024, "precio_especial": 28000}, {"id_item": 1031, "precio_especial": 15000}],
}


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Administrador", id_usuario: int = 2) -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(id_usuario, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


def restaurantes_de_prueba() -> InMemoryRestauranteRepository:
    """Precondición: el restaurante 12 está activo y tiene los ítems 1024 y 1031."""
    restaurantes = InMemoryRestauranteRepository()
    restaurantes.crear_si_no_existe(Restaurante(12, "Central", menu=(
        ItemMenu("Bandeja paisa", "ALMUERZO", id_item=1024, precio=32000),
        ItemMenu("Ensalada", "ALMUERZO", id_item=1031, precio=18000),
    )))
    restaurantes.crear_si_no_existe(Restaurante(13, "Cerrado", estado="INACTIVO"))
    return restaurantes


def usar_menus(menus) -> None:
    """Fija el caso de uso con el repositorio dado y hoy = 2026-12-01."""
    caso = ProgramarMenuEspecialUseCase(restaurantes_de_prueba(), menus, lambda: HOY)
    app.dependency_overrides[obtener_caso_programar_menu_especial] = lambda: caso


@pytest.fixture
def cliente():
    app.dependency_overrides.clear()
    usar_menus(InMemoryMenuEspecialRepository())
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def programar(cliente: TestClient, rol="Administrador", **cambios):
    return cliente.post(RUTA, headers=encabezados(rol), json={**CUERPO, **cambios})


# ── Caso 1 y Caso 3 ─────────────────────────────────────────────────────


def test_caso1_programacion_exitosa(cliente: TestClient) -> None:
    respuesta = programar(cliente)

    assert respuesta.status_code == 201
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Menú especial programado exitosamente",
        "errorCode": None,
        "data": {
            "id_menu_especial": 1,
            "id_restaurante": 12,
            "nombre": "Menú de temporada alta",
            "fecha_inicio": "2026-12-15",
            "fecha_fin": "2027-01-10",
            "total_items": 2,
            "estado": "PROGRAMADO",
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = programar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_menu_especial", "id_restaurante", "nombre", "fecha_inicio", "fecha_fin", "total_items", "estado"}
    for campo in ("id_menu_especial", "id_restaurante", "total_items"):
        assert isinstance(data[campo], int), campo
    for campo in ("nombre", "estado"):
        assert isinstance(data[campo], str), campo
    for campo in ("fecha_inicio", "fecha_fin"):
        assert date.fromisoformat(data[campo]).isoformat() == data[campo]
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


# ── Caso 2: restaurante inexistente o inactivo ──────────────────────────


@pytest.mark.parametrize("id_restaurante", [9999, 13])
def test_caso2_restaurante_inexistente_o_inactivo(cliente: TestClient, id_restaurante) -> None:
    respuesta = programar(cliente, id_restaurante=id_restaurante)

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error(
        "No existe un restaurante aliado activo con el identificador indicado", "NOT_FOUND"
    )


# ── Caso 4 y demás 400 ──────────────────────────────────────────────────


def test_caso4_rango_de_fechas_invalido(cliente: TestClient) -> None:
    respuesta = programar(cliente, fecha_inicio="2027-01-10", fecha_fin="2026-12-15")

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "La fecha de fin no puede ser anterior a la fecha de inicio", "BAD_REQUEST"
    )


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"fecha_inicio": "2026-11-20"}, "La fecha de inicio no puede ser anterior a la fecha actual"),
        ({"items": [{"id_item": 1024, "precio_especial": 0}]}, "El precio especial del ítem 1024 debe ser un número mayor a 0"),
        ({"items": [{"id_item": 7777, "precio_especial": 1000}]}, "El ítem 7777 no pertenece al restaurante 12"),
        ({"items": []}, "Debe indicar al menos un ítem con precio especial"),
    ],
)
def test_otros_datos_invalidos(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = programar(cliente, **cambios)
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, mensaje)


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"id_restaurante": "12"}, "El identificador del restaurante debe ser un entero positivo"),
        ({"items": [{"id_item": 1024, "precio_especial": "32000"}]}, "El precio especial de cada ítem debe ser un número mayor a 0"),
        ({"items": "1024"}, "Los items deben ser una lista de objetos con id_item y precio_especial"),
        ({"fecha_fin": 20270110}, "La fecha_fin debe tener el formato YYYY-MM-DD"),
    ],
)
def test_tipos_invalidos_responden_400_en_espanol(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = programar(cliente, **cambios)
    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(mensaje, "VALIDATION_ERROR")


# ── 409: vigencias cruzadas ─────────────────────────────────────────────


def test_vigencia_cruzada_responde_409(cliente: TestClient) -> None:
    programar(cliente)
    respuesta = programar(cliente, nombre="Navidad", fecha_inicio="2026-12-20", fecha_fin="2026-12-26")

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error(
        "El ítem 1024 ya tiene un precio especial con vigencia cruzada en el menú especial 1", "CONFLICT"
    )


# ── Caso 5 ──────────────────────────────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryMenuEspecialRepository):
        def registrar(self, menu):
            raise ConnectionError("BD no disponible")

    usar_menus(RepositorioCaido())
    respuesta = programar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error("No fue posible programar el menú especial", "SERVICE_UNAVAILABLE")


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.post(RUTA, json=CUERPO).status_code == 401


@pytest.mark.parametrize("rol", ["Cliente", "Conductor", "Guía"])
def test_rol_distinto_de_administrador_responde_403(cliente: TestClient, rol) -> None:
    assert programar(cliente, rol=rol).status_code == 403


# ── Con los datos de demostración: la carta muestra el precio especial ──


def test_demo_menu_vigente_cambia_el_precio_en_la_carta() -> None:
    app.dependency_overrides.clear()
    obtener_repositorio_menus_especiales.cache_clear()
    try:
        with TestClient(app) as c:
            hoy = hoy_en_colombia().isoformat()
            creado = c.post(RUTA, headers=encabezados(), json={**CUERPO, "fecha_inicio": hoy, "fecha_fin": hoy})
            assert (creado.status_code, creado.json()["data"]["estado"]) == (201, "VIGENTE")
            carta = c.get("/api/v1/alimentacion/menu?id_restaurante=12", headers=encabezados("Cliente", 1)).json()
            precios = {i["id_item"]: i["precio"] for i in carta["data"]["items"]}
            assert (precios[1024], precios[1031], precios[1029]) == (28000, 15000, 22000)
    finally:
        obtener_repositorio_menus_especiales.cache_clear()


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][RUTA]["post"]

    assert set(operacion["responses"]) == {"201", "400", "401", "403", "404", "409", "503"}
    cuerpo = operacion["requestBody"]["content"]["application/json"]["schema"]
    assert cuerpo["$ref"].endswith("ProgramarMenuEspecialRequest")
    exito = operacion["responses"]["201"]["content"]["application/json"]["example"]
    assert (exito["data"]["estado"], exito["data"]["total_items"]) == ("PROGRAMADO", 2)
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "La fecha de fin no puede ser anterior a la fecha de inicio"
