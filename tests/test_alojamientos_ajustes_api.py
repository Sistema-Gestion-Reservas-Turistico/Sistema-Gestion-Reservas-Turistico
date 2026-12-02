from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.ajustes_alojamiento import obtener_repositorio_ajustes_alojamiento
from app.api.dependencies.alojamientos import obtener_repositorio_alojamientos
from app.api.dependencies.paquetes import (
    obtener_disponibilidad_hotel,
    obtener_repositorio_asignaciones_alojamiento,
)
from app.domain.entities.alojamiento import Alojamiento, HabitacionAlojamiento
from app.domain.entities.asignacion_alojamiento import AsignacionAlojamiento
from app.domain.interfaces.asignacion_alojamiento import DisponibilidadHotelService
from app.main import app
from app.repositories.adapters.in_memory_ajuste_alojamiento_repository import (
    InMemoryAjusteAlojamientoRepository,
)
from app.repositories.adapters.in_memory_alojamiento_repository import InMemoryAlojamientoRepository
from app.repositories.adapters.in_memory_asignacion_alojamiento_repository import (
    InMemoryAsignacionAlojamientoRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt


RUTA = "/api/v1/alojamiento/admin/ajustes"
CAMBIO = {"id_paquete": 301, "tipo_ajuste": "CAMBIO", "id_alojamiento_nuevo": 31, "motivo": "Overbooking del hotel"}


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Administrador") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(1, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


class DispoFija(DisponibilidadHotelService):
    """API_INT_DispoHotel simulada."""

    def __init__(self, libres: int = 50, falla: Exception | None = None) -> None:
        self.libres, self.falla = libres, falla

    def habitaciones_libres(self, id_alojamiento, tipo_habitacion, fecha_ingreso, fecha_salida):
        if self.falla:
            raise self.falla
        return self.libres


@pytest.fixture
def asignaciones() -> InMemoryAsignacionAlojamientoRepository:
    """Precondición: el paquete 301 tiene asignado el alojamiento 27."""
    repo = InMemoryAsignacionAlojamientoRepository()
    repo.crear(AsignacionAlojamiento(0, 301, 27, "DOBLE", 5, date(2027, 2, 5), date(2027, 2, 8)), 20)
    return repo


@pytest.fixture
def cliente(asignaciones):
    alojamientos = InMemoryAlojamientoRepository()
    for id_alojamiento, dobles in ((27, 20), (31, 10)):
        alojamientos.crear_si_no_existe(Alojamiento(
            id_alojamiento, f"Hotel {id_alojamiento}", "Calle 1", 63001,
            (HabitacionAlojamiento("DOBLE", dobles, 2, 150000.0),),
        ))
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_asignaciones_alojamiento] = proveer(asignaciones)
    app.dependency_overrides[obtener_repositorio_alojamientos] = proveer(alojamientos)
    app.dependency_overrides[obtener_repositorio_ajustes_alojamiento] = proveer(InMemoryAjusteAlojamientoRepository())
    app.dependency_overrides[obtener_disponibilidad_hotel] = proveer(DispoFija())
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def ajustar(cliente: TestClient, rol="Administrador", **cambios):
    cuerpo = {k: v for k, v in {**CAMBIO, **cambios}.items() if v is not ...}
    return cliente.post(RUTA, headers=encabezados(rol), json=cuerpo)


# ── Caso 1 y Caso 3: cambio exitoso y estructura ────────────────────────


def test_caso1_cambio_de_alojamiento_exitoso(cliente: TestClient, asignaciones) -> None:
    respuesta = ajustar(cliente)

    assert respuesta.status_code == 201
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Ajuste de alojamiento registrado exitosamente",
        "errorCode": None,
        "data": {
            "id_ajuste": 1,
            "id_paquete": 301,
            "tipo_ajuste": "CAMBIO",
            "id_alojamiento_anterior": 27,
            "id_alojamiento_nuevo": 31,
            "estado_asignacion": "AJUSTADA",
        },
    }
    assert asignaciones.listar_por_paquete(301)[0].id_alojamiento == 31


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = ajustar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_ajuste", "id_paquete", "tipo_ajuste", "id_alojamiento_anterior", "id_alojamiento_nuevo", "estado_asignacion"}
    for campo in ("id_ajuste", "id_paquete", "id_alojamiento_anterior", "id_alojamiento_nuevo"):
        assert isinstance(data[campo], int), campo
    assert isinstance(data["tipo_ajuste"], str) and isinstance(data["estado_asignacion"], str)
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


def test_cancelacion(cliente: TestClient, asignaciones) -> None:
    data = ajustar(cliente, tipo_ajuste="CANCELACION", id_alojamiento_nuevo=...).json()["data"]
    assert (data["id_alojamiento_nuevo"], data["estado_asignacion"]) == (None, "CANCELADA")
    assert asignaciones.listar_por_paquete(301)[0].vigente is False


# ── Caso 2: sin disponibilidad ──────────────────────────────────────────


def test_caso2_alojamiento_nuevo_sin_disponibilidad(cliente: TestClient) -> None:
    app.dependency_overrides[obtener_disponibilidad_hotel] = proveer(DispoFija(libres=2))
    respuesta = ajustar(cliente, motivo=...)  # el Caso 2 no envía motivo

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error(
        "El alojamiento nuevo no tiene habitaciones disponibles para las fechas del grupo", "CONFLICT"
    )


# ── Caso 4: alojamiento nuevo no indicado y demás 400 ───────────────────


def test_caso4_alojamiento_nuevo_no_indicado(cliente: TestClient) -> None:
    respuesta = cliente.post(RUTA, headers=encabezados(), json={"id_paquete": 301, "tipo_ajuste": "CAMBIO"})

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "Para un cambio o traslado debe indicar el nuevo alojamiento", "BAD_REQUEST"
    )


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"motivo": ...}, "Debe indicar el motivo del ajuste"),
        ({"tipo_ajuste": "MUDANZA"}, "El tipo de ajuste debe ser CAMBIO, TRASLADO o CANCELACION"),
        ({"id_alojamiento_nuevo": 27}, "El alojamiento nuevo debe ser distinto del actual"),
    ],
)
def test_otros_datos_invalidos(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = ajustar(cliente, **cambios)
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, mensaje)


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"id_paquete": "301"}, "El identificador del paquete debe ser un entero positivo"),
        ({"id_alojamiento_nuevo": "31"}, "El identificador del alojamiento nuevo debe ser un entero positivo"),
    ],
)
def test_tipos_invalidos_responden_400_en_espanol(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = ajustar(cliente, **cambios)
    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(mensaje, "VALIDATION_ERROR")


# ── 404 ─────────────────────────────────────────────────────────────────


def test_paquete_sin_alojamiento_responde_404(cliente: TestClient) -> None:
    respuesta = ajustar(cliente, id_paquete=9999)
    assert sin_timestamp(respuesta.json()) == error("El paquete no tiene un alojamiento asignado", "NOT_FOUND")


def test_alojamiento_nuevo_inexistente_responde_404(cliente: TestClient) -> None:
    respuesta = ajustar(cliente, id_alojamiento_nuevo=999)
    assert (respuesta.status_code, respuesta.json()["message"]) == (
        404, "No existe un alojamiento activo con el identificador indicado",
    )


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryAjusteAlojamientoRepository):
        def registrar(self, ajuste):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_ajustes_alojamiento] = proveer(RepositorioCaido())
    respuesta = ajustar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible registrar el ajuste de alojamiento", "SERVICE_UNAVAILABLE"
    )


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.post(RUTA, json=CAMBIO).status_code == 401


@pytest.mark.parametrize("rol", ["Cliente", "Conductor", "Guía"])
def test_rol_distinto_de_administrador_responde_403(cliente: TestClient, rol) -> None:
    assert ajustar(cliente, rol=rol).status_code == 403


# ── Con los datos demo y API_INT_DispoHotel real ────────────────────────


def test_flujo_con_datos_demo() -> None:
    caches = (obtener_repositorio_asignaciones_alojamiento, obtener_repositorio_alojamientos, obtener_repositorio_ajustes_alojamiento)
    app.dependency_overrides.clear()
    for cache in caches:
        cache.cache_clear()
    admin = encabezados()
    try:
        with TestClient(app) as c:
            # Hotel 28 sin habitaciones DOBLES: el grupo no cabe.
            assert c.post(RUTA, headers=admin, json={**CAMBIO, "id_alojamiento_nuevo": 28}).status_code == 409
            cambio = c.post(RUTA, headers=admin, json=CAMBIO)
            assert (cambio.status_code, cambio.json()["data"]["id_alojamiento_anterior"]) == (201, 27)
            cancelacion = c.post(RUTA, headers=admin, json={"id_paquete": 301, "tipo_ajuste": "CANCELACION", "motivo": "x"})
            assert cancelacion.json()["data"]["id_alojamiento_anterior"] == 31
    finally:
        for cache in caches:
            cache.cache_clear()


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][RUTA]["post"]

    assert set(operacion["responses"]) == {"201", "400", "401", "403", "404", "409", "503"}
    assert "API_INT_DispoHotel" in operacion["description"]
    exito = operacion["responses"]["201"]["content"]["application/json"]["example"]
    assert (exito["data"]["id_alojamiento_anterior"], exito["data"]["id_alojamiento_nuevo"]) == (27, 31)
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "Para un cambio o traslado debe indicar el nuevo alojamiento"
