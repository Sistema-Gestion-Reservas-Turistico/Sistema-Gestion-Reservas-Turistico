from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.alojamientos import obtener_repositorio_alojamientos
from app.api.dependencies.paquetes import obtener_disponibilidad_hotel
from app.domain.entities.alojamiento import Alojamiento, HabitacionAlojamiento
from app.domain.interfaces.asignacion_alojamiento import DisponibilidadHotelService
from app.main import app
from app.repositories.adapters.in_memory_alojamiento_repository import (
    InMemoryAlojamientoRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt


def ruta(id_alojamiento) -> str:
    return f"/api/v1/alojamiento/catalogo/{id_alojamiento}/habitaciones"


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Cliente") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(101, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


class InventarioCompleto(DisponibilidadHotelService):
    """API_INT_DispoHotel simulada: todas las habitaciones del tipo libres."""

    def __init__(self, alojamientos) -> None:
        self._alojamientos = alojamientos

    def habitaciones_libres(self, id_alojamiento, tipo_habitacion, fecha_ingreso, fecha_salida):
        hotel = self._alojamientos.obtener_por_id(id_alojamiento)
        return sum(h.cantidad for h in hotel.habitaciones if h.tipo_habitacion == tipo_habitacion)


@pytest.fixture
def alojamientos() -> InMemoryAlojamientoRepository:
    """Precondición: el 27 tiene SENCILLA, DOBLE, TRIPLE y FAMILIAR."""
    repo = InMemoryAlojamientoRepository()
    repo.crear_si_no_existe(Alojamiento(27, "Hotel 27", "Calle 1", 63001, (
        HabitacionAlojamiento("SENCILLA", 8, 1, 120000.0),
        HabitacionAlojamiento("DOBLE", 20, 2, 180000.0),
        HabitacionAlojamiento("TRIPLE", 6, 3, 260000.0),
        HabitacionAlojamiento("FAMILIAR", 3, 4, 320000.0),
    )))
    repo.crear_si_no_existe(Alojamiento(29, "Inactivo", "Calle 3", 63001,
                                        (HabitacionAlojamiento("DOBLE", 2, 2, 1.0),), estado="INACTIVO"))
    return repo


@pytest.fixture
def cliente(alojamientos):
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_alojamientos] = proveer(alojamientos)
    app.dependency_overrides[obtener_disponibilidad_hotel] = proveer(InventarioCompleto(alojamientos))
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def consultar(cliente: TestClient, id_alojamiento=27, rol="Cliente", **parametros):
    return cliente.get(ruta(id_alojamiento), params=parametros, headers=encabezados(rol))


# ── Caso 1 y Caso 3: habitaciones para tres personas y estructura ───────


def test_caso1_habitaciones_para_tres_personas(cliente: TestClient) -> None:
    respuesta = consultar(cliente, personas=3)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Consulta de habitaciones exitosa",
        "errorCode": None,
        "data": {
            "id_alojamiento": 27,
            "personas": 3,
            "total": 2,
            "habitaciones": [
                {"tipo_habitacion": "TRIPLE", "nombre": "Triple", "capacidad_personas": 3, "disponibles": 6, "precio_noche": 260000},
                {"tipo_habitacion": "FAMILIAR", "nombre": "Familiar", "capacidad_personas": 4, "disponibles": 3, "precio_noche": 320000},
            ],
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = consultar(cliente, personas=3).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_alojamiento", "personas", "total", "habitaciones"}
    for campo in ("id_alojamiento", "personas", "total"):
        assert isinstance(data[campo], int), campo
    for habitacion in data["habitaciones"]:
        assert set(habitacion) == {"tipo_habitacion", "nombre", "capacidad_personas", "disponibles", "precio_noche"}
        assert isinstance(habitacion["capacidad_personas"], int) and isinstance(habitacion["disponibles"], int)
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


def test_sin_personas_devuelve_todos_los_tipos(cliente: TestClient) -> None:
    data = consultar(cliente).json()["data"]
    assert data["personas"] is None
    assert [h["tipo_habitacion"] for h in data["habitaciones"]] == ["SENCILLA", "DOBLE", "TRIPLE", "FAMILIAR"]


@pytest.mark.parametrize("rol", ["Cliente", "Administrador", "Conductor"])
def test_cualquier_rol_autenticado_puede_consultar(cliente: TestClient, rol) -> None:
    assert consultar(cliente, rol=rol, personas=3).status_code == 200


# ── Caso 2: ningún tipo cubre al grupo ──────────────────────────────────


def test_caso2_ningun_tipo_cubre_al_grupo(cliente: TestClient) -> None:
    respuesta = consultar(cliente, personas=12)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "No existen habitaciones para el número de personas indicado",
        "errorCode": "NO_RESULTS",
        "data": {"id_alojamiento": 27, "personas": 12, "total": 0, "habitaciones": []},
    }


# ── Caso 4: personas inválido y demás errores ───────────────────────────


@pytest.mark.parametrize("personas", ["0", "-1", "tres", "2.5"])
def test_caso4_personas_invalido_responde_400(cliente: TestClient, personas) -> None:
    respuesta = consultar(cliente, personas=personas)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "El número de personas debe ser un entero mayor a 0", "BAD_REQUEST"
    )


def test_identificador_invalido_responde_400(cliente: TestClient) -> None:
    respuesta = consultar(cliente, "abc")
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, "El identificador del alojamiento no es válido")


@pytest.mark.parametrize("id_alojamiento", [9999, 29])
def test_alojamiento_inexistente_o_inactivo_responde_404(cliente: TestClient, id_alojamiento) -> None:
    respuesta = consultar(cliente, id_alojamiento, personas=3)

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
    respuesta = consultar(cliente, personas=3)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible consultar los tipos de habitación", "SERVICE_UNAVAILABLE"
    )


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_o_token_invalido_responde_401(cliente: TestClient) -> None:
    assert cliente.get(ruta(27)).status_code == 401
    assert cliente.get(ruta(27), headers={"Authorization": "Bearer x"}).status_code == 401


# ── Con el hotel demo y API_INT_DispoHotel real ─────────────────────────


def test_hotel_demo_con_disponibilidad_real() -> None:
    app.dependency_overrides.clear()
    obtener_repositorio_alojamientos.cache_clear()
    try:
        with TestClient(app) as test_client:
            data = test_client.get(ruta(27), params={"personas": 3}, headers=encabezados()).json()["data"]
            assert [(h["tipo_habitacion"], h["disponibles"]) for h in data["habitaciones"]] == [
                ("TRIPLE", 6), ("FAMILIAR", 3),
            ]
    finally:
        obtener_repositorio_alojamientos.cache_clear()


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_alojamiento}")]["get"]

    assert set(operacion["responses"]) == {"200", "400", "401", "404", "503"}
    personas = next(p for p in operacion["parameters"] if p["name"] == "personas")
    assert (personas["in"], personas["required"]) == ("query", False)
    ejemplos = operacion["responses"]["200"]["content"]["application/json"]["examples"]
    assert [h["nombre"] for h in ejemplos["para_tres_personas"]["value"]["data"]["habitaciones"]] == ["Triple", "Familiar"]
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "El número de personas debe ser un entero mayor a 0"
