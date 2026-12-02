from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.pagos import obtener_repositorio_transacciones
from app.api.dependencies.reservas import obtener_repositorio_reservas
from app.domain.entities.reserva import Reserva
from app.domain.entities.transaccion_pago import ESTADO_TX_APROBADA, ESTADO_TX_RECHAZADA, TransaccionPago
from app.main import app
from app.repositories.adapters.in_memory_reserva_repository import InMemoryReservaRepository
from app.repositories.adapters.in_memory_transaccion_pago_repository import InMemoryTransaccionPagoRepository
from app.services.security.jwt_tokens import crear_token_jwt
from app.services.use_cases.actualizar_estado_vehiculo import ZONA_HORARIA_COLOMBIA


RUTA = "/api/v1/pagos/recibos"
CLIENTE = 1
PAGO = datetime(2026, 10, 25, 20, 40, tzinfo=ZONA_HORARIA_COLOMBIA)


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(id_usuario: int = CLIENTE) -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(id_usuario, 'Cliente')}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


@pytest.fixture
def cliente():
    """Precondición: el cliente 1 tiene TX-880012 APROBADA y TX-880011 RECHAZADA."""
    reservas = InMemoryReservaRepository()
    reservas.crear_si_no_existe(Reserva(9001, CLIENTE, 301))
    reservas.crear_si_no_existe(Reserva(9003, CLIENTE, 301))
    reservas.crear_si_no_existe(Reserva(9100, 77, 301))
    transacciones = InMemoryTransaccionPagoRepository()
    transacciones.crear_si_no_existe(TransaccionPago(
        "TX-880012", 9001, "RES-9001-1", 23205000, "PSE", ESTADO_TX_APROBADA,
        creada_en=PAGO, actualizada_en=PAGO, numero_recibo="REC-2027-0001",
    ))
    transacciones.crear_si_no_existe(TransaccionPago(
        "TX-880011", 9003, "RES-9003-1", 100000, "PSE", ESTADO_TX_RECHAZADA, actualizada_en=PAGO,
    ))
    transacciones.crear_si_no_existe(TransaccionPago(
        "TX-880099", 9100, "RES-9100-1", 100000, "PSE", ESTADO_TX_APROBADA, actualizada_en=PAGO,
        numero_recibo="REC-2026-0099",
    ))
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_reservas] = proveer(reservas)
    app.dependency_overrides[obtener_repositorio_transacciones] = proveer(transacciones)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def consultar(cliente: TestClient, params=None, id_usuario=CLIENTE):
    return cliente.get(RUTA, params=params, headers=encabezados(id_usuario))


# ── Caso 1 y Caso 3 ─────────────────────────────────────────────────────


def test_caso1_recibos_de_un_cliente_con_un_pago_aprobado(cliente: TestClient) -> None:
    respuesta = consultar(cliente)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Consulta de recibos exitosa",
        "errorCode": None,
        "data": {
            "pagina": 1,
            "total": 1,
            "recibos": [
                {
                    "numero_recibo": "REC-2027-0001",
                    "id_transaccion": "TX-880012",
                    "id_reserva": 9001,
                    "fecha_pago": "2026-10-25T20:40:00-05:00",
                    "monto": 23205000,
                    "metodo_pago": "PSE",
                }
            ],
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = consultar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"pagina", "total", "recibos"}
    assert isinstance(data["pagina"], int) and isinstance(data["total"], int)
    for recibo in data["recibos"]:
        assert set(recibo) == {"numero_recibo", "id_transaccion", "id_reserva", "fecha_pago", "monto", "metodo_pago"}
        assert isinstance(recibo["id_reserva"], int) and isinstance(recibo["monto"], int)
        for campo in ("numero_recibo", "id_transaccion", "fecha_pago", "metodo_pago"):
            assert isinstance(recibo[campo], str), campo
        datetime.fromisoformat(recibo["fecha_pago"])
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


def test_paginacion_con_tamano(cliente: TestClient) -> None:
    data = consultar(cliente, {"pagina": 2, "tamano": 1}).json()["data"]
    assert (data["pagina"], data["total"], data["recibos"]) == (2, 1, [])


# ── Caso 2 ──────────────────────────────────────────────────────────────


def test_caso2_cliente_sin_recibos(cliente: TestClient) -> None:
    respuesta = consultar(cliente, id_usuario=55)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "No existen recibos de pago para el cliente",
        "errorCode": "NO_RESULTS",
        "data": {"pagina": 1, "total": 0, "recibos": []},
    }


# ── Caso 4 ──────────────────────────────────────────────────────────────


def test_caso4_pagina_invalida(cliente: TestClient) -> None:
    respuesta = consultar(cliente, {"pagina": 0})

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error("El parámetro pagina debe ser un entero mayor a 0", "BAD_REQUEST")


@pytest.mark.parametrize(
    ("params", "mensaje"),
    [
        ({"pagina": "abc"}, "El parámetro pagina debe ser un entero mayor a 0"),
        ({"tamano": 0}, "El parámetro tamano debe ser un entero mayor a 0"),
        ({"tamano": "-3"}, "El parámetro tamano debe ser un entero mayor a 0"),
    ],
)
def test_paginacion_invalida_responde_400(cliente: TestClient, params, mensaje) -> None:
    respuesta = consultar(cliente, params)
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, mensaje)


# ── Caso 5 ──────────────────────────────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryTransaccionPagoRepository):
        def listar_aprobadas(self, ids_reserva):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_transacciones] = proveer(RepositorioCaido())
    respuesta = consultar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error("No fue posible consultar los recibos de pago", "SERVICE_UNAVAILABLE")


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.get(RUTA).status_code == 401


# ── Con los datos de demostración ───────────────────────────────────────


def test_demo_recibo_del_cliente_de_prueba() -> None:
    app.dependency_overrides.clear()
    with TestClient(app) as c:
        token = c.post(
            "/api/v1/auth/login", json={"correo": "cliente.activo@correo.com", "password": "Viaje2026"}
        ).json()["data"]["token"]
        data = c.get(RUTA, headers={"Authorization": f"Bearer {token}"}).json()["data"]

    # Otra prueba puede haber aprobado un pago más reciente en el repositorio compartido.
    recibo = next(r for r in data["recibos"] if r["id_transaccion"] == "TX-880000")
    assert (recibo["numero_recibo"], recibo["id_transaccion"], recibo["id_reserva"], recibo["fecha_pago"]) == (
        "REC-2026-0001", "TX-880000", 9002, "2026-10-25T20:40:00-05:00",
    )


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][RUTA]["get"]

    assert set(operacion["responses"]) == {"200", "400", "401", "503"}
    assert {p["name"] for p in operacion["parameters"]} == {"pagina", "tamano"}
    ejemplos = operacion["responses"]["200"]["content"]["application/json"]["examples"]
    assert ejemplos["con_recibos"]["value"]["data"]["recibos"][0]["numero_recibo"] == "REC-2027-0001"
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "El parámetro pagina debe ser un entero mayor a 0"
