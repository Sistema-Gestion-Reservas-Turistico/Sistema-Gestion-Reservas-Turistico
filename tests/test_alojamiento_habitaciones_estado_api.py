from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.huespedes import obtener_repositorio_huespedes
from app.domain.entities.huesped import OCUPACION_OCUPADA, Habitacion
from app.main import app
from app.repositories.adapters.in_memory_huesped_repository import InMemoryHuespedRepository
from app.services.security.jwt_tokens import crear_token_jwt


def ruta(id_habitacion) -> str:
    return f"/api/v1/alojamiento/habitaciones/{id_habitacion}/estado"


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Administrador") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(2, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


@pytest.fixture
def cliente():
    """Precondición: la 101 está LIMPIA y sin huéspedes; la 102 está ocupada."""
    repo = InMemoryHuespedRepository()
    repo.crear_habitacion_si_no_existe(Habitacion(101, 27, "101", "DOBLE", 2))
    repo.crear_habitacion_si_no_existe(Habitacion(102, 27, "102", "DOBLE", 2, ocupacion=OCUPACION_OCUPADA))
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_huespedes] = proveer(repo)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def cambiar(cliente: TestClient, id_habitacion=101, estado="EN_LIMPIEZA", rol="Administrador"):
    return cliente.patch(ruta(id_habitacion), headers=encabezados(rol), json={"estado_limpieza": estado})


# ── Caso 1 y Caso 3 ─────────────────────────────────────────────────────


def test_caso1_habitacion_pasa_a_limpieza(cliente: TestClient) -> None:
    respuesta = cambiar(cliente)

    assert respuesta.status_code == 200
    cuerpo = sin_timestamp(respuesta.json())
    fecha = cuerpo["data"].pop("fecha_actualizacion")
    assert cuerpo == {
        "success": True,
        "message": "Estado de la habitación actualizado exitosamente",
        "errorCode": None,
        "data": {"id_habitacion": 101, "numero": "101", "estado_limpieza": "EN_LIMPIEZA", "disponible_para_huespedes": False},
    }
    assert fecha.endswith("-05:00")


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = cambiar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_habitacion", "numero", "estado_limpieza", "disponible_para_huespedes", "fecha_actualizacion"}
    assert isinstance(data["id_habitacion"], int)
    assert isinstance(data["numero"], str) and isinstance(data["estado_limpieza"], str)
    assert isinstance(data["disponible_para_huespedes"], bool)
    assert datetime.fromisoformat(data["fecha_actualizacion"]).tzinfo is not None
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


def test_vuelve_a_limpia_y_queda_disponible(cliente: TestClient) -> None:
    cambiar(cliente)
    data = cambiar(cliente, estado="LIMPIA").json()["data"]
    assert (data["estado_limpieza"], data["disponible_para_huespedes"]) == ("LIMPIA", True)


def test_mismo_estado_responde_200_sin_cambios(cliente: TestClient) -> None:
    respuesta = cambiar(cliente, estado="LIMPIA")
    assert respuesta.status_code == 200
    assert respuesta.json()["message"] == "La habitación ya tenía el estado solicitado; no se realizaron cambios"


# ── Caso 2: habitación inexistente ──────────────────────────────────────


def test_caso2_habitacion_inexistente(cliente: TestClient) -> None:
    respuesta = cambiar(cliente, 9999, "LIMPIA")

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error("No existe una habitación con el identificador indicado", "NOT_FOUND")


# ── Caso 4 y demás 400 ──────────────────────────────────────────────────


def test_caso4_estado_invalido(cliente: TestClient) -> None:
    respuesta = cambiar(cliente, estado="SUCIA")

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "El estado debe ser LIMPIA, EN_LIMPIEZA o FUERA_DE_SERVICIO", "BAD_REQUEST"
    )


@pytest.mark.parametrize("cuerpo", [{}, None])
def test_estado_obligatorio(cliente: TestClient, cuerpo) -> None:
    kwargs = {} if cuerpo is None else {"json": cuerpo}
    respuesta = cliente.patch(ruta(101), headers=encabezados(), **kwargs)
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, "Debe indicar el estado de limpieza")


def test_estado_que_no_es_texto(cliente: TestClient) -> None:
    respuesta = cambiar(cliente, estado=3)
    assert sin_timestamp(respuesta.json()) == error(
        "El estado debe ser LIMPIA, EN_LIMPIEZA o FUERA_DE_SERVICIO", "VALIDATION_ERROR"
    )


def test_id_invalido(cliente: TestClient) -> None:
    respuesta = cambiar(cliente, "abc")
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, "El identificador de la habitación no es válido")


# ── 409 ─────────────────────────────────────────────────────────────────


def test_ocupada_no_pasa_a_fuera_de_servicio(cliente: TestClient) -> None:
    respuesta = cambiar(cliente, 102, "FUERA_DE_SERVICIO")
    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error("Una habitación ocupada no puede pasar a FUERA_DE_SERVICIO", "CONFLICT")


# ── Caso 5 ──────────────────────────────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryHuespedRepository):
        def actualizar_limpieza(self, id_habitacion, estado, ahora):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_huespedes] = proveer(RepositorioCaido())
    respuesta = cambiar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible actualizar el estado de la habitación", "SERVICE_UNAVAILABLE"
    )


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.patch(ruta(101), json={"estado_limpieza": "LIMPIA"}).status_code == 401


@pytest.mark.parametrize("rol", ["Cliente", "Conductor", "Guía"])
def test_rol_distinto_de_administrador_responde_403(cliente: TestClient, rol) -> None:
    assert cambiar(cliente, rol=rol).status_code == 403


# ── Con los datos de demostración (HU-38) ───────────────────────────────


def test_demo_habitaciones_del_hotel_27() -> None:
    app.dependency_overrides.clear()
    obtener_repositorio_huespedes.cache_clear()
    try:
        with TestClient(app) as c:
            assert cambiar(c, 101, "FUERA_DE_SERVICIO").status_code == 409  # ocupada por 7001
            assert cambiar(c, 204).json()["data"]["disponible_para_huespedes"] is False
            limpia = cambiar(c, 206, "LIMPIA").json()["data"]
            assert (limpia["estado_limpieza"], limpia["disponible_para_huespedes"]) == ("LIMPIA", True)
    finally:
        obtener_repositorio_huespedes.cache_clear()


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_habitacion}")]["patch"]

    assert set(operacion["responses"]) == {"200", "400", "401", "403", "404", "409", "503"}
    esquema = operacion["requestBody"]["content"]["application/json"]["schema"]
    assert any(o.get("$ref", "").endswith("ActualizarEstadoHabitacionRequest") for o in esquema["anyOf"])
    exito = operacion["responses"]["200"]["content"]["application/json"]["example"]
    assert (exito["data"]["estado_limpieza"], exito["data"]["disponible_para_huespedes"]) == ("EN_LIMPIEZA", False)
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "El estado debe ser LIMPIA, EN_LIMPIEZA o FUERA_DE_SERVICIO"
