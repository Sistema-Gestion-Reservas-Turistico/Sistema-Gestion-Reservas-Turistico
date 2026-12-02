from collections.abc import Iterable
from dataclasses import replace
from threading import Lock

from app.domain.entities.transaccion_pago import (
    ESTADO_TX_APROBADA,
    ESTADO_TX_PENDIENTE,
    ESTADO_TX_RECHAZADA,
    TransaccionPago,
    numero_recibo,
)
from app.domain.exceptions.pagos import (
    PagoEnProcesoError,
    PagoYaAprobadoError,
    TransaccionNoEncontradaError,
)
from app.domain.interfaces.pagos import TransaccionPagoRepository


class InMemoryTransaccionPagoRepository(TransaccionPagoRepository):
    def __init__(self) -> None:
        self._transacciones: dict[str, TransaccionPago] = {}
        self._lock = Lock()

    def listar_por_reserva(self, id_reserva: int) -> list[TransaccionPago]:
        with self._lock:
            return [t for t in self._transacciones.values() if t.id_reserva == id_reserva]

    def obtener(self, id_transaccion: str) -> TransaccionPago | None:
        with self._lock:
            return self._transacciones.get(id_transaccion)

    def registrar(self, transaccion: TransaccionPago) -> TransaccionPago:
        with self._lock:
            # Revisar y guardar bajo el mismo lock: dos envíos simultáneos de
            # la misma reserva no pueden quedar ambos PENDIENTES (cobro doble).
            de_la_reserva = [t for t in self._transacciones.values() if t.id_reserva == transaccion.id_reserva]
            if any(t.estado == ESTADO_TX_APROBADA for t in de_la_reserva):
                raise PagoYaAprobadoError()
            if any(t.estado == ESTADO_TX_PENDIENTE for t in de_la_reserva):
                raise PagoEnProcesoError()
            self._transacciones[transaccion.id_transaccion] = transaccion
            return transaccion

    def aplicar_resultado(
        self, id_transaccion: str, estado: str, ahora, motivo_rechazo: str | None = None
    ) -> tuple[TransaccionPago, bool]:
        with self._lock:
            transaccion = self._transacciones.get(id_transaccion)
            if transaccion is None:
                raise TransaccionNoEncontradaError()
            if transaccion.final or transaccion.estado == estado:
                return transaccion, False  # evento repetido o tardío: no cambia nada
            actualizada = replace(transaccion, estado=estado, actualizada_en=ahora)
            if estado == ESTADO_TX_RECHAZADA:
                actualizada = replace(actualizada, motivo_rechazo=motivo_rechazo)
            if estado == ESTADO_TX_APROBADA:
                # HU-60: el recibo se numera al aprobarse, bajo el mismo lock,
                # así dos aprobaciones simultáneas no repiten número.
                prefijo = numero_recibo(ahora.year, 0)[:-4]
                emitidos = sum(
                    1 for t in self._transacciones.values() if (t.numero_recibo or "").startswith(prefijo)
                )
                actualizada = replace(actualizada, numero_recibo=numero_recibo(ahora.year, emitidos + 1))
            self._transacciones[id_transaccion] = actualizada
            return actualizada, True

    def registrar_alerta_rechazo(
        self, id_transaccion: str, cupo_liberado: bool, notificacion_enviada: bool
    ) -> TransaccionPago:
        with self._lock:
            transaccion = self._transacciones.get(id_transaccion)
            if transaccion is None:
                raise TransaccionNoEncontradaError()
            actualizada = replace(transaccion, cupo_liberado=cupo_liberado, notificacion_enviada=notificacion_enviada)
            self._transacciones[id_transaccion] = actualizada
            return actualizada

    def listar_aprobadas(self, ids_reserva: Iterable[int]) -> list[TransaccionPago]:
        reservas = set(ids_reserva)
        with self._lock:
            return [t for t in self._transacciones.values() if t.aprobada and t.id_reserva in reservas]

    def crear_si_no_existe(self, transaccion: TransaccionPago) -> None:
        """Para datos de demostración."""
        with self._lock:
            self._transacciones.setdefault(transaccion.id_transaccion, transaccion)
