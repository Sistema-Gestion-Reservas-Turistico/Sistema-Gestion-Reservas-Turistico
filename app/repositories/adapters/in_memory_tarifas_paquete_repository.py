from threading import Lock

from app.domain.entities.tarifas_paquete import TarifasPaquete
from app.domain.interfaces.tarifas_paquete import (
    PlanAlimentacionRepository,
    TarifasPaqueteRepository,
)


class InMemoryTarifasPaqueteRepository(TarifasPaqueteRepository):
    def __init__(self) -> None:
        self._por_paquete: dict[int, TarifasPaquete] = {}
        self._lock = Lock()

    def obtener(self, id_paquete: int) -> TarifasPaquete | None:
        with self._lock:
            return self._por_paquete.get(id_paquete)

    def guardar(self, tarifas: TarifasPaquete) -> TarifasPaquete:
        with self._lock:
            self._por_paquete[tarifas.id_paquete] = tarifas
            return tarifas


class InMemoryPlanAlimentacionRepository(PlanAlimentacionRepository):
    def __init__(self) -> None:
        self._con_plan: set[int] = set()
        self._lock = Lock()

    def tiene_plan(self, id_paquete: int) -> bool:
        with self._lock:
            return id_paquete in self._con_plan

    def registrar_plan(self, id_paquete: int) -> None:
        with self._lock:
            self._con_plan.add(id_paquete)
