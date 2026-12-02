from datetime import date, datetime, timedelta

import pytest

from app.domain.entities.paquete_turistico import ESTADO_PUBLICADO, PaqueteTuristico
from app.domain.entities.reserva import ESTADO_CANCELADA, ESTADO_PAGADA, Reserva
from app.domain.entities.transaccion_pago import ESTADO_TX_APROBADA, TransaccionPago
from app.domain.exceptions.pagos import (
    DatosPagoInvalidosError,
    EventoPagoInvalidoError,
    FirmaEventoInvalidaError,
    PagoEnProcesoError,
    PagoYaAprobadoError,
    PasarelaNoDisponibleError,
    PersistenciaPagoError,
    PrecioNoDisponibleError,
    ReservaNoPagableError,
    TransaccionNoEncontradaError,
)
from app.domain.exceptions.reserva import ReservaNoEncontradaError
from app.domain.models.pagos import ProcesarPagoCreate
from app.domain.entities.costeo_paquete import MontosEnPesos
from app.domain.interfaces.pagos import CosteoTotalService
from app.repositories.adapters.in_memory_paquete_turistico_repository import InMemoryPaqueteTuristicoRepository
from app.repositories.adapters.in_memory_reserva_repository import InMemoryReservaRepository
from app.repositories.adapters.in_memory_transaccion_pago_repository import InMemoryTransaccionPagoRepository
from app.repositories.adapters.notificacion_reserva_interna import NotificacionReservaInterna
from app.repositories.adapters.pasarela_wompi_simulada import TOKEN_PASARELA_CAIDA, PasarelaWompiSimulada
from app.services.use_cases.actualizar_estado_vehiculo import ZONA_HORARIA_COLOMBIA
from app.services.use_cases.confirmar_pago_webhook import ConfirmarPagoWebhookUseCase, firmar_evento
from app.services.use_cases.procesar_pago import ProcesarPagoUseCase


CLIENTE = 1
SECRETO = "secreto_de_prueba"
AHORA = datetime(2026, 12, 2, 10, 0, tzinfo=ZONA_HORARIA_COLOMBIA)


class CosteoSimulado(CosteoTotalService):
    """API_INT_CosteoTotal simulada: el 301 vale 23.205.000; el 303 no tiene costos."""

    def desglose_reserva(self, reserva):
        if reserva.id_paquete != 301:
            raise PrecioNoDisponibleError()
        return MontosEnPesos(4500000, 12000000, 3000000, 19500000, 3705000, 23205000)


def paquete(id_paquete, precio):
    return PaqueteTuristico(
        id_paquete, "Paquete", "d", 15, "AVENTURA", "MEDIO", date(2027, 2, 5), date(2027, 2, 8), 20, "",
        ESTADO_PUBLICADO, precio=precio,
    )


class Entorno:
    def __init__(self) -> None:
        self.paquetes = InMemoryPaqueteTuristicoRepository()
        self.paquetes.crear_si_no_existe(paquete(301, 11602500))
        self.paquetes.crear_si_no_existe(paquete(303, None))
        self.reservas = InMemoryReservaRepository()
        for reserva in (
            Reserva(9001, CLIENTE, 301, cantidad_personas=2, metodo_pago="PSE"),
            Reserva(9002, CLIENTE, 301, estado_reserva=ESTADO_PAGADA, metodo_pago="PSE"),
            Reserva(9003, CLIENTE, 301, estado_reserva=ESTADO_CANCELADA, metodo_pago="PSE"),
            Reserva(9004, CLIENTE, 301),  # sin método de pago
            Reserva(9005, CLIENTE, 301, metodo_pago="PSE", cupo_retenido_hasta=AHORA - timedelta(minutes=1)),
            Reserva(9006, CLIENTE, 303, metodo_pago="PSE"),  # paquete sin costos
            Reserva(9100, 77, 301, metodo_pago="PSE"),
        ):
            self.reservas.crear_si_no_existe(reserva)
        self.transacciones = InMemoryTransaccionPagoRepository()
        self.pasarela = PasarelaWompiSimulada()
        self.notificador = NotificacionReservaInterna()

    def procesar(self, id_reserva=9001, token="tok_demo_123", cliente=CLIENTE):
        caso = ProcesarPagoUseCase(
            self.reservas, self.transacciones, CosteoSimulado(), self.pasarela, lambda: AHORA,
            paquetes=self.paquetes,
        )
        return caso.ejecutar(cliente, ProcesarPagoCreate(id_reserva, token))

    def webhook(self, evento):
        caso = ConfirmarPagoWebhookUseCase(self.transacciones, self.reservas, self.notificador, SECRETO, lambda: AHORA)
        return caso.ejecutar(evento)


def evento(tx="TX-880001", status="APPROVED", monto=23205000, ref="RES-9001-1", secreto=SECRETO, ts=1796200000):
    e = {
        "event": "transaction.updated",
        "data": {"transaction": {"id": tx, "status": status, "amount_in_cents": monto * 100, "reference": ref}},
        "signature": {"properties": ["transaction.id", "transaction.status", "transaction.amount_in_cents"], "checksum": ""},
        "timestamp": ts,
    }
    e["signature"]["checksum"] = firmar_evento(e, secreto)
    return e


@pytest.fixture
def entorno() -> Entorno:
    return Entorno()


# ── Procesar: monto y envío a la pasarela ───────────────────────────────


def test_envia_el_pago_y_queda_pendiente(entorno) -> None:
    respuesta = entorno.procesar()
    data = respuesta.data
    assert respuesta.mensaje == "Pago enviado a la pasarela. Estamos esperando la confirmación"
    assert (data.id_transaccion, data.id_reserva, data.monto, data.moneda) == ("TX-880001", 9001, 23205000, "COP")
    assert (data.metodo_pago, data.estado, data.referencia) == ("PSE", "PENDIENTE", "RES-9001-1")
    assert entorno.pasarela.solicitudes[0]["amount_in_cents"] == 2320500000


def test_el_monto_es_el_total_de_costeo_total(entorno) -> None:
    reserva = entorno.reservas.obtener_por_id(9001)
    assert CosteoSimulado().monto_reserva(reserva) == 23205000


def test_paquete_sin_costos(entorno) -> None:
    with pytest.raises(PrecioNoDisponibleError):
        entorno.procesar(9006)


# ── Validaciones (400 / 404 / 409) ──────────────────────────────────────


@pytest.mark.parametrize(
    ("id_reserva", "token", "mensaje"),
    [
        (9001, None, "Debe indicar la reserva y el token de pago"),
        (None, "tok", "Debe indicar la reserva y el token de pago"),
        (9001, "  ", "Debe indicar la reserva y el token de pago"),
        (0, "tok_demo", "El identificador de la reserva debe ser un entero positivo"),
        (9001, "tok con espacios", "El token de pago no tiene un formato válido"),
    ],
)
def test_datos_invalidos(entorno, id_reserva, token, mensaje) -> None:
    with pytest.raises(DatosPagoInvalidosError, match=mensaje):
        entorno.procesar(id_reserva, token)


@pytest.mark.parametrize("id_reserva", [9999, 9100])
def test_reserva_inexistente_o_ajena(entorno, id_reserva) -> None:
    with pytest.raises(ReservaNoEncontradaError):
        entorno.procesar(id_reserva)


def test_reserva_con_pago_aprobado(entorno) -> None:
    with pytest.raises(PagoYaAprobadoError, match="La reserva ya tiene un pago aprobado"):
        entorno.procesar(9002)


def test_transaccion_aprobada_impide_otro_pago_aunque_la_reserva_siga_pendiente(entorno) -> None:
    entorno.transacciones.crear_si_no_existe(TransaccionPago("TX-1", 9001, "RES-9001-1", 1, "PSE", ESTADO_TX_APROBADA))
    with pytest.raises(PagoYaAprobadoError):
        entorno.procesar()


def test_pago_pendiente_impide_un_segundo_envio(entorno) -> None:
    entorno.procesar()
    with pytest.raises(PagoEnProcesoError):
        entorno.procesar()
    assert len(entorno.pasarela.solicitudes) == 1


@pytest.mark.parametrize(
    ("id_reserva", "mensaje"),
    [
        (9003, "La reserva no está pendiente de pago"),
        (9004, "no tiene un método de pago elegido"),
        (9005, "El cupo retenido de la reserva venció"),
    ],
)
def test_reserva_no_pagable(entorno, id_reserva, mensaje) -> None:
    with pytest.raises(ReservaNoPagableError, match=mensaje):
        entorno.procesar(id_reserva)


def test_pasarela_caida_no_crea_transaccion(entorno) -> None:
    with pytest.raises(PasarelaNoDisponibleError):
        entorno.procesar(token=TOKEN_PASARELA_CAIDA)
    assert entorno.transacciones.listar_por_reserva(9001) == []


def test_falla_de_base_de_datos(entorno) -> None:
    class Caido(InMemoryTransaccionPagoRepository):
        def listar_por_reserva(self, id_reserva):
            raise ConnectionError("BD no disponible")

    entorno.transacciones = Caido()
    with pytest.raises(PersistenciaPagoError, match="No fue posible procesar el pago"):
        entorno.procesar()


# ── Webhook: transiciones e idempotencia ────────────────────────────────


def test_aprobado_paga_la_reserva_y_emite_qr(entorno) -> None:
    entorno.procesar()
    resultado = entorno.webhook(evento())
    assert (resultado.estado, resultado.estado_reserva) == ("APROBADA", "PAGADA")
    assert resultado.codigo_qr.startswith("QR-RES-9001-")
    assert entorno.reservas.obtener_por_id(9001).estado_reserva == "PAGADA"
    assert entorno.notificador.codigos_qr[9001] == resultado.codigo_qr


@pytest.mark.parametrize("status", ["DECLINED", "VOIDED", "ERROR"])
def test_rechazado_alerta_y_permite_reintentar(entorno, status) -> None:
    entorno.procesar()
    resultado = entorno.webhook(evento(status=status))
    assert (resultado.estado, resultado.estado_reserva) == ("RECHAZADA", "PENDIENTE_PAGO")
    assert entorno.notificador.alertas_rechazo == [(9001, "TX-880001")]
    reintento = entorno.procesar(token="tok_demo_999").data
    assert (reintento.id_transaccion, reintento.referencia) == ("TX-880002", "RES-9001-2")


def test_evento_repetido_no_cambia_dos_veces(entorno) -> None:
    entorno.procesar()
    entorno.webhook(evento())
    repetido = entorno.webhook(evento())
    assert repetido.mensaje == "Evento de la pasarela ya procesado; no se realizaron cambios"
    assert repetido.codigo_qr is None
    assert len(entorno.notificador.codigos_qr) == 1


def test_evento_tardio_no_revierte_un_estado_final(entorno) -> None:
    entorno.procesar()
    entorno.webhook(evento())
    assert entorno.webhook(evento(status="DECLINED")).estado == "APROBADA"
    assert entorno.notificador.alertas_rechazo == []


def test_pending_no_cambia_nada(entorno) -> None:
    entorno.procesar()
    assert entorno.webhook(evento(status="PENDING")).estado == "PENDIENTE"


def test_firma_invalida(entorno) -> None:
    entorno.procesar()
    with pytest.raises(FirmaEventoInvalidaError):
        entorno.webhook(evento(secreto="otro_secreto"))
    manipulado = evento()
    manipulado["data"]["transaction"]["status"] = "DECLINED"  # cambia un dato firmado
    with pytest.raises(FirmaEventoInvalidaError):
        entorno.webhook(manipulado)
    assert entorno.transacciones.obtener("TX-880001").estado == "PENDIENTE"


@pytest.mark.parametrize(
    ("evento_malo", "mensaje"),
    [
        ([], "debe ser un objeto JSON"),
        ({"event": "nequi.token.updated"}, "Solo se procesan eventos transaction.updated"),
        ({"event": "transaction.updated", "data": {}}, "El evento debe traer data.transaction"),
    ],
)
def test_evento_mal_formado(entorno, evento_malo, mensaje) -> None:
    with pytest.raises(EventoPagoInvalidoError, match=mensaje):
        entorno.webhook(evento_malo)


def test_datos_que_no_coinciden(entorno) -> None:
    entorno.procesar()
    with pytest.raises(EventoPagoInvalidoError, match="El monto del evento no coincide"):
        entorno.webhook(evento(monto=1))
    with pytest.raises(EventoPagoInvalidoError, match="La referencia del evento no coincide"):
        entorno.webhook(evento(ref="RES-9001-9"))
    with pytest.raises(EventoPagoInvalidoError, match="Estado de transacción no soportado"):
        entorno.webhook(evento(status="RARO"))


def test_transaccion_desconocida(entorno) -> None:
    with pytest.raises(TransaccionNoEncontradaError):
        entorno.webhook(evento(tx="TX-999"))
