"""Puertos del módulo de Pagos (HU-58)."""

from abc import ABC, abstractmethod
from collections.abc import Iterable

from app.domain.entities.costeo_paquete import MontosEnPesos
from app.domain.entities.reserva import Reserva
from app.domain.entities.transaccion_pago import TransaccionPago


class TransaccionPagoRepository(ABC):
    @abstractmethod
    def listar_por_reserva(self, id_reserva: int) -> list[TransaccionPago]:
        raise NotImplementedError

    @abstractmethod
    def obtener(self, id_transaccion: str) -> TransaccionPago | None:
        raise NotImplementedError

    @abstractmethod
    def registrar(self, transaccion: TransaccionPago) -> TransaccionPago:
        """Guarda de forma atómica.

        Lanza ``PagoYaAprobadoError`` o ``PagoEnProcesoError`` si la reserva ya
        tiene una transacción APROBADA o PENDIENTE (evita cobros dobles).
        """
        raise NotImplementedError

    def listar_aprobadas(self, ids_reserva: Iterable[int]) -> list[TransaccionPago]:
        """HU-60: transacciones APROBADA de esas reservas."""
        raise NotImplementedError

    @abstractmethod
    def aplicar_resultado(
        self, id_transaccion: str, estado: str, ahora, motivo_rechazo: str | None = None
    ) -> tuple[TransaccionPago, bool]:
        """PENDIENTE -> APROBADA | RECHAZADA; devuelve (transacción, si cambió).

        Un evento repetido sobre una transacción ya final no la cambia. Si se
        rechaza, guarda el motivo que informó la pasarela (HU-56).
        """
        raise NotImplementedError

    def registrar_alerta_rechazo(
        self, id_transaccion: str, cupo_liberado: bool, notificacion_enviada: bool
    ) -> TransaccionPago:
        """HU-56: deja constancia de la liberación del cupo y del aviso al cliente."""
        raise NotImplementedError


class CosteoTotalService(ABC):
    """API_INT_CosteoTotal: desglose y monto de una reserva (lo calcula el backend
    con el mismo cálculo de HU-50)."""

    @abstractmethod
    def desglose_reserva(self, reserva: Reserva) -> MontosEnPesos:
        """Lanza ``PrecioNoDisponibleError`` si el paquete no tiene costos definidos."""
        raise NotImplementedError

    def monto_reserva(self, reserva: Reserva) -> int:
        return self.desglose_reserva(reserva).total


class PasarelaPagos(ABC):
    """API_Payment_Wompi (TEC-06). Lanza cualquier excepción si no responde."""

    @abstractmethod
    def crear_transaccion(
        self, referencia: str, monto_en_centavos: int, moneda: str, metodo_pago: str, token_pago: str
    ) -> str:
        """Envía el cobro y devuelve el id de la transacción en la pasarela."""
        raise NotImplementedError


class NotificacionReservaService(ABC):
    """API_INT_NotificaReserva: avisa a Reservas el resultado del pago."""

    @abstractmethod
    def pago_aprobado(self, reserva: Reserva, transaccion: TransaccionPago) -> str:
        """Emite el QR de la reserva pagada y lo devuelve."""
        raise NotImplementedError

    @abstractmethod
    def pago_rechazado(self, reserva: Reserva, transaccion: TransaccionPago) -> bool:
        """Activa la alerta de pago rechazado (HU-56)."""
        raise NotImplementedError
