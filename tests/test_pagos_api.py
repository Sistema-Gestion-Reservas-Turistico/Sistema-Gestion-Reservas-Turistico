from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.pagos import (
    obtener_costeo_total,
    obtener_notificacion_reserva,
    obtener_pasarela_pagos,
    obtener_repositorio_transacciones,
)
from app.api.dependencies.paquetes import obtener_repositorio_paquetes
from app.api.dependencies.reservas import obtener_repositorio_reservas
from app.config import WOMPI_EVENTS_SECRET
from app.domain.entities.costeo_paquete import MontosEnPesos
from app.domain.interfaces.pagos import CosteoTotalService
from app.domain.entities.paquete_turistico import ESTADO_PUBLICADO, PaqueteTuristico
from app.domain.entities.reserva import ESTADO_PAGADA, Reserva
from app.domain.entities.transaccion_pago import ESTADO_TX_APROBADA, TransaccionPago
from app.main import app
from app.repositories.adapters.in_memory_paquete_turistico_repository import InMemoryPaqueteTuristicoRepository
from app.repositories.adapters.in_memory_reserva_repository import InMemoryReservaRepository
from app.repositories.adapters.in_memory_transaccion_pago_repository import InMemoryTransaccionPagoRepository
from app.repositories.adapters.notificacion_reserva_interna import NotificacionReservaInterna
from app.repositories.adapters.pasarela_wompi_simulada import PasarelaWompiSimulada
from app.services.security.jwt_tokens import crear_token_jwt
from app.services.use_cases.confirmar_pago_webhook import firmar_evento


PROCESAR = "/api/v1/pagos/procesar"
WEBHOOK = "/api/v1/pagos/webhook"
CLIENTE = 1


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(id_usuario: int = CLIENTE) -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(id_usuario, 'Cliente')}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


def evento(status="APPROVED", tx="TX-880001", monto=23205000, ref="RES-9001-1"):
    e = {
        "event": "transaction.updated",
        "data": {"transaction": {"id": tx, "status": status, "amount_in_cents": monto * 100, "reference": ref}},
        "signature": {"properties": ["transaction.id", "transaction.status", "transaction.amount_in_cents"], "checksum": ""},
        "timestamp": 1796200000,
    }
    e["signature"]["checksum"] = firmar_evento(e, WOMPI_EVENTS_SECRET)
    return e


class CosteoSimulado(CosteoTotalService):
    def desglose_reserva(self, reserva):
        return MontosEnPesos(4500000, 12000000, 3000000, 19500000, 3705000, 23205000)


@pytest.fixture
def notificador() -> NotificacionReservaInterna:
    return NotificacionReservaInterna()


@pytest.fixture
def cliente(notificador):
    """Precondición: 9001 PENDIENTE_PAGO con PSE (costeo 23.205.000); 9002 con una transacción APROBADA."""
    paquetes = InMemoryPaqueteTuristicoRepository()
    paquetes.crear_si_no_existe(PaqueteTuristico(
        301, "Aventura en el Eje Cafetero", "d", 15, "AVENTURA", "MEDIO", date(2027, 2, 5), date(2027, 2, 8),
        20, "", ESTADO_PUBLICADO, precio=11602500,
    ))
    reservas = InMemoryReservaRepository()
    reservas.crear_si_no_existe(Reserva(9001, CLIENTE, 301, cantidad_personas=2, metodo_pago="PSE"))
    reservas.crear_si_no_existe(Reserva(9002, CLIENTE, 301, estado_reserva=ESTADO_PAGADA, metodo_pago="PSE"))
    transacciones = InMemoryTransaccionPagoRepository()
    transacciones.crear_si_no_existe(TransaccionPago("TX-880000", 9002, "RES-9002-1", 11602500, "PSE", ESTADO_TX_APROBADA))
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_paquetes] = proveer(paquetes)
    app.dependency_overrides[obtener_costeo_total] = proveer(CosteoSimulado())
    app.dependency_overrides[obtener_repositorio_reservas] = proveer(reservas)
    app.dependency_overrides[obtener_repositorio_transacciones] = proveer(transacciones)
    app.dependency_overrides[obtener_pasarela_pagos] = proveer(PasarelaWompiSimulada())
    app.dependency_overrides[obtener_notificacion_reserva] = proveer(notificador)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def procesar(cliente: TestClient, cuerpo=None):
    return cliente.post(PROCESAR, headers=encabezados(), json={"id_reserva": 9001, "token_pago": "tok_demo_123"} if cuerpo is None else cuerpo)


# ── Caso 1 y Caso 3 ─────────────────────────────────────────────────────


def test_caso1_envio_exitoso_del_pago(cliente: TestClient) -> None:
    respuesta = procesar(cliente)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Pago enviado a la pasarela. Estamos esperando la confirmación",
        "errorCode": None,
        "data": {
            "id_transaccion": "TX-880001",
            "id_reserva": 9001,
            "monto": 23205000,
            "moneda": "COP",
            "metodo_pago": "PSE",
            "estado": "PENDIENTE",
            "referencia": "RES-9001-1",
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = procesar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_transaccion", "id_reserva", "monto", "moneda", "metodo_pago", "estado", "referencia"}
    assert isinstance(data["id_reserva"], int) and isinstance(data["monto"], int)
    for campo in ("id_transaccion", "moneda", "metodo_pago", "estado", "referencia"):
        assert isinstance(data[campo], str), campo
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


def test_el_monto_del_cliente_se_ignora(cliente: TestClient) -> None:
    respuesta = procesar(cliente, {"id_reserva": 9001, "token_pago": "tok_demo_123", "monto": 1})
    assert respuesta.json()["data"]["monto"] == 23205000


# ── Caso 2 y demás 409 ──────────────────────────────────────────────────


def test_caso2_reserva_ya_pagada(cliente: TestClient) -> None:
    respuesta = procesar(cliente, {"id_reserva": 9002, "token_pago": "tok_demo_456"})

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error("La reserva ya tiene un pago aprobado", "CONFLICT")


def test_segundo_envio_con_pago_pendiente_responde_409(cliente: TestClient) -> None:
    procesar(cliente)
    respuesta = procesar(cliente)
    assert (respuesta.status_code, respuesta.json()["message"]) == (
        409, "La reserva tiene un pago pendiente de confirmación en la pasarela",
    )


# ── Caso 4 y demás 400 / 404 ────────────────────────────────────────────


@pytest.mark.parametrize("cuerpo", [{"id_reserva": 9001}, {"token_pago": "tok"}, {}])
def test_caso4_cuerpo_incompleto(cliente: TestClient, cuerpo) -> None:
    respuesta = procesar(cliente, cuerpo)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error("Debe indicar la reserva y el token de pago", "BAD_REQUEST")


def test_sin_cuerpo(cliente: TestClient) -> None:
    respuesta = cliente.post(PROCESAR, headers=encabezados())
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, "Debe indicar la reserva y el token de pago")


def test_tipo_invalido(cliente: TestClient) -> None:
    respuesta = procesar(cliente, {"id_reserva": "9001", "token_pago": "tok"})
    assert sin_timestamp(respuesta.json()) == error(
        "El identificador de la reserva debe ser un entero positivo", "VALIDATION_ERROR"
    )


def test_reserva_inexistente_responde_404(cliente: TestClient) -> None:
    respuesta = procesar(cliente, {"id_reserva": 9999, "token_pago": "tok_demo"})
    assert (respuesta.status_code, respuesta.json()["message"]) == (404, "No existe una reserva con el identificador indicado")


# ── Caso 5 ──────────────────────────────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryTransaccionPagoRepository):
        def listar_por_reserva(self, id_reserva):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_transacciones] = proveer(RepositorioCaido())
    respuesta = procesar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error("No fue posible procesar el pago", "SERVICE_UNAVAILABLE")


def test_pasarela_caida_responde_503(cliente: TestClient) -> None:
    respuesta = procesar(cliente, {"id_reserva": 9001, "token_pago": "tok_pasarela_caida"})
    assert (respuesta.status_code, respuesta.json()["message"]) == (
        503, "La pasarela de pagos no está disponible. Intente de nuevo más tarde",
    )


# ── Webhook ─────────────────────────────────────────────────────────────


def test_webhook_aprobado_paga_la_reserva(cliente: TestClient, notificador) -> None:
    procesar(cliente)
    respuesta = cliente.post(WEBHOOK, json=evento())

    assert respuesta.status_code == 200
    data = respuesta.json()["data"]
    assert (data["estado_transaccion"], data["estado_reserva"]) == ("APROBADA", "PAGADA")
    assert data["codigo_qr"] == notificador.codigos_qr[9001]
    assert procesar(cliente).json()["message"] == "La reserva ya tiene un pago aprobado"


def test_webhook_rechazado(cliente: TestClient, notificador) -> None:
    procesar(cliente)
    data = cliente.post(WEBHOOK, json=evento("DECLINED")).json()["data"]
    assert (data["estado_transaccion"], data["estado_reserva"], data["codigo_qr"]) == ("RECHAZADA", "PENDIENTE_PAGO", None)
    assert notificador.alertas_rechazo == [(9001, "TX-880001")]


def test_webhook_idempotente(cliente: TestClient, notificador) -> None:
    procesar(cliente)
    cliente.post(WEBHOOK, json=evento())
    repetido = cliente.post(WEBHOOK, json=evento())
    assert (repetido.status_code, repetido.json()["message"]) == (
        200, "Evento de la pasarela ya procesado; no se realizaron cambios",
    )
    assert len(notificador.codigos_qr) == 1


def test_webhook_con_firma_invalida_responde_401(cliente: TestClient) -> None:
    procesar(cliente)
    malo = evento()
    malo["signature"]["checksum"] = "0" * 64
    respuesta = cliente.post(WEBHOOK, json=malo)
    assert respuesta.status_code == 401
    assert sin_timestamp(respuesta.json()) == error("La firma del evento de la pasarela no es válida", "UNAUTHORIZED")


@pytest.mark.parametrize(("cuerpo", "codigo"), [(b"no es json", 400), (b'{"event": "otro"}', 400)])
def test_webhook_mal_formado(cliente: TestClient, cuerpo, codigo) -> None:
    respuesta = cliente.post(WEBHOOK, content=cuerpo, headers={"Content-Type": "application/json"})
    assert respuesta.status_code == codigo


def test_webhook_transaccion_desconocida_responde_404(cliente: TestClient) -> None:
    assert cliente.post(WEBHOOK, json=evento(tx="TX-1")).status_code == 404


# ── Seguridad ───────────────────────────────────────────────────────────


def test_procesar_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.post(PROCESAR, json={"id_reserva": 9001, "token_pago": "tok"}).status_code == 401


# ── Con los datos de demostración ───────────────────────────────────────


def test_demo_9001_paga_y_9002_ya_pagada() -> None:
    app.dependency_overrides.clear()
    for dependencia in (obtener_repositorio_transacciones, obtener_pasarela_pagos, obtener_repositorio_reservas):
        dependencia.cache_clear()
    try:
        with TestClient(app) as c:
            token = c.post(
                "/api/v1/auth/login", json={"correo": "cliente.activo@correo.com", "password": "Viaje2026"}
            ).json()["data"]["token"]
            h = {"Authorization": f"Bearer {token}"}
            enviado = c.post(PROCESAR, headers=h, json={"id_reserva": 9001, "token_pago": "tok_demo_123"}).json()["data"]
            # El mismo total que muestra el resumen de cobro (HU-59).
            assert (enviado["id_transaccion"], enviado["monto"], enviado["metodo_pago"]) == ("TX-880001", 23205000, "PSE")
            assert c.post(PROCESAR, headers=h, json={"id_reserva": 9002, "token_pago": "tok_demo_456"}).status_code == 409
    finally:
        for dependencia in (obtener_repositorio_transacciones, obtener_pasarela_pagos, obtener_repositorio_reservas):
            dependencia.cache_clear()


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_los_endpoints(cliente: TestClient) -> None:
    paths = cliente.get("/openapi.json").json()["paths"]
    operacion = paths[PROCESAR]["post"]
    assert set(operacion["responses"]) == {"200", "400", "401", "404", "409", "503"}
    exito = operacion["responses"]["200"]["content"]["application/json"]["example"]
    assert (exito["data"]["id_transaccion"], exito["data"]["monto"]) == ("TX-880012", 23205000)
    assert operacion["responses"]["400"]["content"]["application/json"]["example"]["message"] == (
        "Debe indicar la reserva y el token de pago"
    )
    assert set(paths[WEBHOOK]["post"]["responses"]) == {"200", "400", "401", "404", "503"}
