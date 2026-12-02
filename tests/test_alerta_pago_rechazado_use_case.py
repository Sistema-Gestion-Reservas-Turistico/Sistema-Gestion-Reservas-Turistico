from datetime import date, datetime, timedelta

import pytest

from app.domain.entities.costeo_paquete import MontosEnPesos
from app.domain.entities.paquete_turistico import ESTADO_PUBLICADO, PaqueteTuristico
from app.domain.entities.reserva import ESTADO_CANCELADA, Reserva
from app.domain.entities.transaccion_pago import ESTADO_TX_APROBADA, TransaccionPago
from app.domain.entities.usuario import Usuario
from app.domain.exceptions.estado_transaccion import (
    IdentificadorTransaccionInvalidoError,
    PersistenciaEstadoTransaccionError,
    TransaccionDelClienteNoEncontradaError,
)
from app.domain.exceptions.pagos import ReservaNoPagableError
from app.domain.interfaces.pagos import CosteoTotalService
from app.domain.models.pagos import ProcesarPagoCreate
from app.repositories.adapters.in_memory_paquete_turistico_repository import InMemoryPaqueteTuristicoRepository
from app.repositories.adapters.in_memory_reserva_repository import InMemoryReservaRepository
from app.repositories.adapters.in_memory_transaccion_pago_repository import InMemoryTransaccionPagoRepository
from app.repositories.adapters.notificacion_reserva_interna import NotificacionReservaInterna
from app.repositories.adapters.pasarela_wompi_simulada import PasarelaWompiSimulada
from app.repositories.adapters.twilio_sms import SmsSimulado
from app.services.use_cases.actualizar_estado_vehiculo import ZONA_HORARIA_COLOMBIA
from app.services.use_cases.confirmar_pago_webhook import ConfirmarPagoWebhookUseCase, firmar_evento
from app.services.use_cases.consultar_estado_transaccion import ConsultarEstadoTransaccionUseCase
from app.services.use_cases.procesar_pago import ProcesarPagoUseCase


CLIENTE = 1
OTRO = 77
SECRETO = "secreto_de_prueba"
AHORA = datetime(2026, 10, 25, 20, 40, tzinfo=ZONA_HORARIA_COLOMBIA)
MONTO = 23205000


class CosteoFijo(CosteoTotalService):
    def desglose_reserva(self, reserva):
        return MontosEnPesos(4500000, 12000000, 3000000, 19500000, 3705000, MONTO)


class Usuarios:
    """Solo lo que usa la notificación: buscar al cliente por id."""

    def __init__(self, telefono: str | None = "3001234567") -> None:
        self._cliente = Usuario(
            CLIENTE, "CC", "1", "Ana", "Gómez", "ana@correo.com", telefono, "x", "Cliente", "ACTIVO",
            True, AHORA, 0, None, AHORA,
        )

    def buscar_por_id(self, usuario_id):
        return self._cliente if usuario_id == CLIENTE else None


def evento(tx="TX-880001", status="DECLINED", mensaje="Fondos insuficientes", ref="RES-9001-1"):
    transaccion = {"id": tx, "status": status, "amount_in_cents": MONTO * 100, "reference": ref}
    if mensaje is not None:
        transaccion["status_message"] = mensaje
    e = {
        "event": "transaction.updated",
        "data": {"transaction": transaccion},
        "signature": {"properties": ["transaction.id", "transaction.status", "transaction.amount_in_cents"], "checksum": ""},
        "timestamp": 1796200000,
    }
    e["signature"]["checksum"] = firmar_evento(e, SECRETO)
    return e


class Entorno:
    """Paquete 301 con cupo 3: la 9001 (2 personas) es del cliente; la 9100 de otro."""

    def __init__(self) -> None:
        self.paquetes = InMemoryPaqueteTuristicoRepository()
        self.paquetes.crear_si_no_existe(PaqueteTuristico(
            301, "Paquete", "d", 15, "AVENTURA", "MEDIO", date(2027, 2, 5), date(2027, 2, 8), 3, "", ESTADO_PUBLICADO,
        ))
        self.reservas = InMemoryReservaRepository()
        self.reservas.crear_si_no_existe(Reserva(9001, CLIENTE, 301, cantidad_personas=2, metodo_pago="PSE"))
        self.reservas.crear_si_no_existe(Reserva(9100, OTRO, 301, cantidad_personas=1, metodo_pago="PSE"))
        self.transacciones = InMemoryTransaccionPagoRepository()
        self.sms = SmsSimulado()
        self.notificador = NotificacionReservaInterna(Usuarios(), self.sms)
        self.pasarela = PasarelaWompiSimulada()
        self.ahora = AHORA

    def procesar(self, id_reserva=9001, token="tok_demo_123"):
        return ProcesarPagoUseCase(
            self.reservas, self.transacciones, CosteoFijo(), self.pasarela, lambda: self.ahora,
            paquetes=self.paquetes, minutos_retencion=30,
        ).ejecutar(CLIENTE, ProcesarPagoCreate(id_reserva, token))

    def webhook(self, e):
        return ConfirmarPagoWebhookUseCase(
            self.transacciones, self.reservas, self.notificador, SECRETO, lambda: self.ahora
        ).ejecutar(e)

    def estado(self, id_transaccion="TX-880001", cliente=CLIENTE):
        return ConsultarEstadoTransaccionUseCase(self.transacciones, self.reservas).ejecutar(id_transaccion, cliente)


@pytest.fixture
def entorno() -> Entorno:
    return Entorno()


@pytest.fixture
def rechazada(entorno) -> Entorno:
    entorno.procesar()
    entorno.webhook(evento())
    return entorno


# ── Rechazo: motivo, cupo y notificación única ──────────────────────────


def test_alerta_de_una_transaccion_rechazada(rechazada) -> None:
    respuesta = rechazada.estado()
    data = respuesta.data

    assert respuesta.mensaje == "Consulta del estado de la transacción exitosa"
    assert (data.id_transaccion, data.id_reserva, data.estado, data.motivo_rechazo) == (
        "TX-880001", 9001, "RECHAZADA", "Fondos insuficientes",
    )
    assert (data.cupo_liberado, data.notificacion_enviada, data.puede_reintentar) == (True, True, True)


def test_el_rechazo_libera_el_cupo_y_la_reserva_sigue_pendiente(rechazada) -> None:
    reserva = rechazada.reservas.obtener_por_id(9001)
    assert (reserva.estado_reserva, reserva.cupo_liberado_en, reserva.ocupa_cupo_en(AHORA)) == (
        "PENDIENTE_PAGO", AHORA, False,
    )


def test_notifica_por_correo_y_sms_una_sola_vez(rechazada) -> None:
    rechazada.webhook(evento())  # evento repetido
    rechazada.webhook(evento(status="ERROR"))  # evento tardío sobre un estado final

    mensaje = "Tu pago de la reserva 9001 no se completó (Fondos insuficientes). Puedes reintentarlo desde la plataforma."
    assert rechazada.sms.enviados == [("+573001234567", mensaje)]
    assert rechazada.notificador.correos_rechazo == [("ana@correo.com", mensaje)]
    assert rechazada.notificador.alertas_rechazo == [(9001, "TX-880001")]


@pytest.mark.parametrize(
    ("status", "motivo"),
    [
        ("DECLINED", "Transacción rechazada por la entidad financiera"),
        ("VOIDED", "Transacción anulada"),
        ("ERROR", "Error al procesar el pago en la pasarela"),
    ],
)
def test_motivo_por_defecto_si_la_pasarela_no_lo_envia(entorno, status, motivo) -> None:
    entorno.procesar()
    entorno.webhook(evento(status=status, mensaje=None))
    assert entorno.estado().data.motivo_rechazo == motivo


def test_sms_caido_no_tumba_el_webhook_y_el_correo_cuenta(entorno) -> None:
    class SmsCaido(SmsSimulado):
        def enviar(self, telefono, mensaje):
            raise TimeoutError("Twilio no responde")

    entorno.notificador = NotificacionReservaInterna(Usuarios(), SmsCaido())
    entorno.procesar()
    assert entorno.webhook(evento()).estado == "RECHAZADA"
    assert entorno.estado().data.notificacion_enviada is True


def test_notificacion_que_falla_queda_como_no_enviada(entorno) -> None:
    class NotificadorCaido(NotificacionReservaInterna):
        def pago_rechazado(self, reserva, transaccion):
            raise ConnectionError("sin servicio")

    entorno.notificador = NotificadorCaido()
    entorno.procesar()
    entorno.webhook(evento())
    data = entorno.estado().data
    assert (data.estado, data.cupo_liberado, data.notificacion_enviada) == ("RECHAZADA", True, False)


def test_cliente_sin_telefono_recibe_solo_el_correo(entorno) -> None:
    entorno.notificador = NotificacionReservaInterna(Usuarios(telefono=None), entorno.sms)
    entorno.procesar()
    entorno.webhook(evento())
    assert (entorno.sms.enviados, len(entorno.notificador.correos_rechazo)) == ([], 1)


# ── Reintento ───────────────────────────────────────────────────────────


def test_el_reintento_vuelve_a_retener_el_cupo(rechazada) -> None:
    reintento = rechazada.procesar(token="tok_demo_999").data
    reserva = rechazada.reservas.obtener_por_id(9001)

    assert (reintento.id_transaccion, reintento.referencia) == ("TX-880002", "RES-9001-2")
    assert (reserva.cupo_liberado_en, reserva.cupo_retenido_hasta) == (None, AHORA + timedelta(minutes=30))
    assert reserva.ocupa_cupo_en(AHORA)
    # Con otro intento en curso ya no se ofrece reintentar la rechazada.
    assert rechazada.estado().data.puede_reintentar is False


def test_reintento_sin_cupo_disponible(rechazada) -> None:
    # Mientras el cupo estaba liberado, otra reserva tomó 2 de los 3 lugares.
    rechazada.reservas.crear_si_no_existe(Reserva(9200, OTRO, 301, cantidad_personas=2))
    with pytest.raises(ReservaNoPagableError, match="Ya no hay cupos disponibles en el paquete para reintentar el pago"):
        rechazada.procesar(token="tok_demo_999")


# ── Otros estados ───────────────────────────────────────────────────────


def test_transaccion_pendiente(entorno) -> None:
    entorno.procesar()
    data = entorno.estado().data
    assert (data.estado, data.motivo_rechazo, data.cupo_liberado, data.notificacion_enviada, data.puede_reintentar) == (
        "PENDIENTE", None, False, False, False,
    )


def test_transaccion_aprobada(entorno) -> None:
    entorno.procesar()
    entorno.webhook(evento(status="APPROVED", mensaje=None))
    data = entorno.estado().data
    assert (data.estado, data.motivo_rechazo, data.puede_reintentar) == ("APROBADA", None, False)


def test_rechazada_de_una_reserva_cancelada_no_se_puede_reintentar(rechazada) -> None:
    reserva = rechazada.reservas.obtener_por_id(9001)
    rechazada.reservas = InMemoryReservaRepository()
    rechazada.reservas.crear_si_no_existe(Reserva(9001, CLIENTE, 301, estado_reserva=ESTADO_CANCELADA))
    assert reserva.estado_reserva == "PENDIENTE_PAGO"
    assert rechazada.estado().data.puede_reintentar is False


# ── Errores ─────────────────────────────────────────────────────────────


def test_transaccion_inexistente(entorno) -> None:
    with pytest.raises(TransaccionDelClienteNoEncontradaError, match="No existe una transacción del cliente con el identificador indicado"):
        entorno.estado("TX-000000")


def test_transaccion_de_otro_cliente(entorno) -> None:
    entorno.transacciones.crear_si_no_existe(
        TransaccionPago("TX-777", 9100, "RES-9100-1", 1, "PSE", ESTADO_TX_APROBADA)
    )
    with pytest.raises(TransaccionDelClienteNoEncontradaError):
        entorno.estado("TX-777")
    assert entorno.estado("TX-777", cliente=OTRO).data.id_reserva == 9100


@pytest.mark.parametrize("id_transaccion", ["!!", "", "  ", "TX 1", "TX/1", "x" * 65, "TX-1;DROP"])
def test_identificador_invalido(entorno, id_transaccion) -> None:
    with pytest.raises(IdentificadorTransaccionInvalidoError, match="El identificador de la transacción no es válido"):
        entorno.estado(id_transaccion)


def test_falla_de_base_de_datos(entorno) -> None:
    class Caido(InMemoryTransaccionPagoRepository):
        def obtener(self, id_transaccion):
            raise ConnectionError("BD no disponible")

    entorno.transacciones = Caido()
    with pytest.raises(PersistenciaEstadoTransaccionError, match="No fue posible consultar el estado de la transacción"):
        entorno.estado()
