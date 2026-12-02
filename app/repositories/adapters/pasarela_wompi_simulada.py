"""API_Payment_Wompi simulada (sandbox local) mientras se configura TEC-06.

Acepta cualquier token y devuelve ids TX-880001, TX-880002... El resultado
(aprobado o rechazado) no lo decide aquí: llega después por el webhook, como
en la pasarela real. El token ``tok_pasarela_caida`` simula que la pasarela
no responde.
"""

from itertools import count
from threading import Lock

from app.domain.interfaces.pagos import PasarelaPagos


TOKEN_PASARELA_CAIDA = "tok_pasarela_caida"


class PasarelaWompiSimulada(PasarelaPagos):
    def __init__(self, primer_id: int = 880001) -> None:
        self._ids = count(primer_id)
        self._lock = Lock()
        self.solicitudes: list[dict] = []

    def crear_transaccion(
        self, referencia: str, monto_en_centavos: int, moneda: str, metodo_pago: str, token_pago: str
    ) -> str:
        if token_pago == TOKEN_PASARELA_CAIDA:
            raise ConnectionError("La pasarela no respondió")
        with self._lock:
            id_transaccion = f"TX-{next(self._ids)}"
            self.solicitudes.append(
                {
                    "id": id_transaccion,
                    "reference": referencia,
                    "amount_in_cents": monto_en_centavos,
                    "currency": moneda,
                    "payment_method_type": metodo_pago,
                }
            )
            return id_transaccion
