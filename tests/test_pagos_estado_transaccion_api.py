import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.pagos import obtener_repositorio_transacciones
from app.api.dependencies.reservas import obtener_repositorio_reservas
from app.config import WOMPI_EVENTS_SECRET
from app.domain.entities.reserva import Reserva
from app.domain.entities.transaccion_pago import ESTADO_TX_RECHAZADA, TransaccionPago
from app.main import app
from app.repositories.adapters.in_memory_reserva_repository import InMemoryReservaRepository
from app.repositories.adapters.in_memory_transaccion_pago_repository import InMemoryTransaccionPagoRepository
from app.services.security.jwt_tokens import crear_token_jwt
from app.services.use_cases.confirmar_pago_webhook import firmar_evento


CLIENTE = 1


def ruta(id_transaccion) -> str:
    return f"/api/v1/pagos/{id_transaccion}/estado"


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
    """Precondición: TX-880012 del cliente fue rechazada por fondos insuficientes."""
    reservas = InMemoryReservaRepository()
    reservas.crear_si_no_existe(Reserva(9001, CLIENTE, 301, metodo_pago="PSE"))
    reservas.crear_si_no_existe(Reserva(9100, 77, 301, metodo_pago="PSE"))
    transacciones = InMemoryTransaccionPagoRepository()
    transacciones.crear_si_no_existe(TransaccionPago(
        "TX-880012", 9001, "RES-9001-1", 23205000, "PSE", ESTADO_TX_RECHAZADA,
        motivo_rechazo="Fondos insuficientes", cupo_liberado=True, notificacion_enviada=True,
    ))
    transacciones.crear_si_no_existe(TransaccionPago("TX-880099", 9100, "RES-9100-1", 1, "PSE", ESTADO_TX_RECHAZADA))
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_reservas] = proveer(reservas)
    app.dependency_overrides[obtener_repositorio_transacciones] = proveer(transacciones)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def consultar(cliente: TestClient, id_transaccion="TX-880012"):
    return cliente.get(ruta(id_transaccion), headers=encabezados())


# ── Caso 1 y Caso 3 ─────────────────────────────────────────────────────


def test_caso1_alerta_de_una_transaccion_rechazada(cliente: TestClient) -> None:
    respuesta = consultar(cliente)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Consulta del estado de la transacción exitosa",
        "errorCode": None,
        "data": {
            "id_transaccion": "TX-880012",
            "id_reserva": 9001,
            "estado": "RECHAZADA",
            "motivo_rechazo": "Fondos insuficientes",
            "cupo_liberado": True,
            "notificacion_enviada": True,
            "puede_reintentar": True,
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = consultar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {
        "id_transaccion", "id_reserva", "estado", "motivo_rechazo", "cupo_liberado", "notificacion_enviada",
        "puede_reintentar",
    }
    assert isinstance(data["id_reserva"], int)
    for campo in ("id_transaccion", "estado", "motivo_rechazo"):
        assert isinstance(data[campo], str), campo
    for campo in ("cupo_liberado", "notificacion_enviada", "puede_reintentar"):
        assert isinstance(data[campo], bool), campo
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


# ── Caso 2 ──────────────────────────────────────────────────────────────


@pytest.mark.parametrize("id_transaccion", ["TX-000000", "TX-880099"])
def test_caso2_transaccion_inexistente_o_ajena(cliente: TestClient, id_transaccion) -> None:
    respuesta = consultar(cliente, id_transaccion)

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error(
        "No existe una transacción del cliente con el identificador indicado", "NOT_FOUND"
    )


# ── Caso 4 ──────────────────────────────────────────────────────────────


def test_caso4_identificador_invalido(cliente: TestClient) -> None:
    respuesta = consultar(cliente, "!!")

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error("El identificador de la transacción no es válido", "BAD_REQUEST")


# ── Caso 5 ──────────────────────────────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryTransaccionPagoRepository):
        def obtener(self, id_transaccion):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_transacciones] = proveer(RepositorioCaido())
    respuesta = consultar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible consultar el estado de la transacción", "SERVICE_UNAVAILABLE"
    )


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.get(ruta("TX-880012")).status_code == 401


# ── Flujo completo con los datos de demostración ────────────────────────


def test_demo_pago_rechazado_por_webhook_y_reintento() -> None:
    app.dependency_overrides.clear()
    for dependencia in (obtener_repositorio_reservas, obtener_repositorio_transacciones):
        dependencia.cache_clear()
    with TestClient(app) as c:
        token = c.post(
            "/api/v1/auth/login", json={"correo": "cliente.activo@correo.com", "password": "Viaje2026"}
        ).json()["data"]["token"]
        auth = {"Authorization": f"Bearer {token}"}
        tx = c.post("/api/v1/pagos/procesar", json={"id_reserva": 9001, "token_pago": "tok_demo_123"}, headers=auth).json()["data"]
        evento = {
            "event": "transaction.updated",
            "data": {"transaction": {
                "id": tx["id_transaccion"], "status": "DECLINED", "status_message": "Fondos insuficientes",
                "amount_in_cents": tx["monto"] * 100, "reference": tx["referencia"],
            }},
            "signature": {"properties": ["transaction.id", "transaction.status", "transaction.amount_in_cents"], "checksum": ""},
            "timestamp": 1796200000,
        }
        evento["signature"]["checksum"] = firmar_evento(evento, WOMPI_EVENTS_SECRET)
        assert c.post("/api/v1/pagos/webhook", json=evento).status_code == 200
        estado = c.get(ruta(tx["id_transaccion"]), headers=auth).json()["data"]
        reintento = c.post("/api/v1/pagos/procesar", json={"id_reserva": 9001, "token_pago": "tok_demo_456"}, headers=auth)
    for dependencia in (obtener_repositorio_reservas, obtener_repositorio_transacciones):
        dependencia.cache_clear()

    assert (estado["estado"], estado["motivo_rechazo"]) == ("RECHAZADA", "Fondos insuficientes")
    assert (estado["cupo_liberado"], estado["notificacion_enviada"], estado["puede_reintentar"]) == (True, True, True)
    assert reintento.status_code == 200


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_transaccion}")]["get"]

    assert set(operacion["responses"]) == {"200", "400", "401", "404", "503"}
    assert "webhook" in operacion["description"]
    exito = operacion["responses"]["200"]["content"]["application/json"]["example"]
    assert (exito["data"]["estado"], exito["data"]["motivo_rechazo"]) == ("RECHAZADA", "Fondos insuficientes")
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "El identificador de la transacción no es válido"
