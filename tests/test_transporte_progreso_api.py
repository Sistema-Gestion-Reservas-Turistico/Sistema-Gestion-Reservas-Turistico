from datetime import date, datetime, time

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.transporte_rutas import obtener_reloj_progreso, obtener_repositorio_viajes
from app.main import app
from app.repositories.adapters.in_memory_viaje_programado_repository import InMemoryViajeProgramadoRepository
from app.services.security.jwt_tokens import crear_token_jwt
from app.services.use_cases.actualizar_estado_vehiculo import ZONA_HORARIA_COLOMBIA


SIMULADA = datetime(2027, 2, 5, 8, 15, tzinfo=ZONA_HORARIA_COLOMBIA)


def ruta(id_ruta, fecha: str | None = "2027-02-05") -> str:
    base = f"/api/v1/transporte/rutas/{id_ruta}/progreso"
    return base if fecha is None else f"{base}?fecha={fecha}"


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Cliente", id_usuario: int = 1) -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(id_usuario, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


@pytest.fixture
def cliente():
    """Precondición: viaje demo de la ruta 44 el 2027-02-05 (07:00-09:30); hora simulada 08:15."""
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_reloj_progreso] = lambda: (lambda: SIMULADA)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def consultar(cliente: TestClient, id_ruta=44, fecha="2027-02-05"):
    return cliente.get(ruta(id_ruta, fecha), headers=encabezados())


# ── Caso 1 y Caso 3 ─────────────────────────────────────────────────────


def test_caso1_progreso_a_mitad_del_trayecto(cliente: TestClient) -> None:
    respuesta = consultar(cliente)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Consulta del progreso del trayecto exitosa",
        "errorCode": None,
        "data": {
            "id_ruta": 44,
            "fecha": "2027-02-05",
            "hora_inicio": "07:00",
            "hora_fin": "09:30",
            "hora_consulta": "08:15",
            "porcentaje_avance": 50.0,
            "paradas_completadas": 2,
            "total_paradas": 3,
            "estado_viaje": "EN_CURSO",
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = consultar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {
        "id_ruta", "fecha", "hora_inicio", "hora_fin", "hora_consulta",
        "porcentaje_avance", "paradas_completadas", "total_paradas", "estado_viaje",
    }
    for campo in ("id_ruta", "paradas_completadas", "total_paradas"):
        assert isinstance(data[campo], int), campo
    for campo in ("hora_inicio", "hora_fin", "hora_consulta", "estado_viaje"):
        assert isinstance(data[campo], str), campo
    assert isinstance(data["porcentaje_avance"], float)
    assert date.fromisoformat(data["fecha"]).isoformat() == data["fecha"]
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


@pytest.mark.parametrize(
    ("hora", "porcentaje", "estado"),
    [(time(6, 30), 0.0, "PROGRAMADO"), (time(10, 0), 100.0, "FINALIZADO")],
)
def test_antes_y_despues_del_viaje(cliente: TestClient, hora, porcentaje, estado) -> None:
    ahora = datetime.combine(date(2027, 2, 5), hora, tzinfo=ZONA_HORARIA_COLOMBIA)
    app.dependency_overrides[obtener_reloj_progreso] = lambda: (lambda: ahora)
    data = consultar(cliente).json()["data"]
    assert (data["porcentaje_avance"], data["estado_viaje"]) == (porcentaje, estado)


# ── Caso 2: sin viaje programado ────────────────────────────────────────


@pytest.mark.parametrize(("id_ruta", "fecha"), [(44, "2027-03-01"), (9999, "2027-02-05")])
def test_caso2_sin_viaje_programado(cliente: TestClient, id_ruta, fecha) -> None:
    respuesta = consultar(cliente, id_ruta, fecha)

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error(
        "No existe un viaje programado para la ruta y la fecha indicadas", "NOT_FOUND"
    )


# ── Caso 4 y demás 400 ──────────────────────────────────────────────────


def test_caso4_fecha_con_formato_invalido(cliente: TestClient) -> None:
    respuesta = consultar(cliente, fecha="05-02-2027")

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error("La fecha debe tener el formato YYYY-MM-DD", "BAD_REQUEST")


def test_fecha_obligatoria(cliente: TestClient) -> None:
    respuesta = consultar(cliente, fecha=None)
    assert (respuesta.status_code, respuesta.json()["message"]) == (
        400, "Debe indicar la fecha del viaje en formato YYYY-MM-DD",
    )


def test_id_de_ruta_invalido(cliente: TestClient) -> None:
    respuesta = consultar(cliente, "abc")
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, "El identificador de la ruta no es válido")


# ── Caso 5 ──────────────────────────────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryViajeProgramadoRepository):
        def obtener(self, id_ruta, fecha):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_viajes] = lambda: RepositorioCaido()
    respuesta = consultar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible consultar el progreso del trayecto", "SERVICE_UNAVAILABLE"
    )


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.get(ruta(44)).status_code == 401


@pytest.mark.parametrize("rol", ["Cliente", "Guía", "Conductor", "Administrador"])
def test_cualquier_rol_autenticado(cliente: TestClient, rol) -> None:
    assert cliente.get(ruta(44), headers=encabezados(rol)).status_code == 200


# ── Reloj simulado por configuración (demos) ────────────────────────────


def test_hora_simulada_por_configuracion(monkeypatch) -> None:
    import app.api.dependencies.transporte_rutas as dependencias

    monkeypatch.setattr(dependencias, "HORA_SIMULADA_PROGRESO", "2027-02-05T08:15")
    assert dependencias.obtener_reloj_progreso()() == SIMULADA
    monkeypatch.setattr(dependencias, "HORA_SIMULADA_PROGRESO", "")
    assert dependencias.obtener_reloj_progreso()().tzinfo is not None


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"]["/api/v1/transporte/rutas/{id_ruta}/progreso"]["get"]

    assert set(operacion["responses"]) == {"200", "400", "401", "404", "503"}
    assert "fecha" in {p["name"] for p in operacion["parameters"]}
    exito = operacion["responses"]["200"]["content"]["application/json"]["example"]
    assert (exito["data"]["porcentaje_avance"], exito["data"]["estado_viaje"]) == (50.0, "EN_CURSO")
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "La fecha debe tener el formato YYYY-MM-DD"
