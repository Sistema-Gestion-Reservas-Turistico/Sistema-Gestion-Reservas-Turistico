from decimal import Decimal
from threading import Lock

from app.domain.interfaces.tarifas import TarifaTransporteRepository


class InMemoryTarifaTransporteRepository(TarifaTransporteRepository):
    def __init__(self) -> None:
        self._tarifas: dict[int, Decimal] = {}
        self._lock = Lock()

    def obtener_tarifa_dia(self, id_vehiculo: int) -> Decimal | None:
        with self._lock:
            return self._tarifas.get(id_vehiculo)

    def definir_tarifa_dia(self, id_vehiculo: int, valor: Decimal) -> None:
        with self._lock:
            self._tarifas[id_vehiculo] = Decimal(valor)
