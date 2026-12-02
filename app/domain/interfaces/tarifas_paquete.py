from abc import ABC, abstractmethod

from app.domain.entities.alimentacion import PlanAlimentacion
from app.domain.entities.tarifas_paquete import TarifasPaquete


class TarifasPaqueteRepository(ABC):
    """Tarifas por componente de cada paquete (NEW-07)."""

    @abstractmethod
    def obtener(self, id_paquete: int) -> TarifasPaquete | None:
        raise NotImplementedError

    @abstractmethod
    def guardar(self, tarifas: TarifasPaquete) -> TarifasPaquete:
        """Reemplaza las tarifas anteriores del paquete, si las había."""
        raise NotImplementedError


class PlanAlimentacionRepository(ABC):
    """Plan de alimentación de cada paquete (HU-49). Un paquete tiene a lo
    sumo uno; NEW-07 lo consulta para exigir ``costo_alimentacion``."""

    @abstractmethod
    def obtener(self, id_paquete: int) -> PlanAlimentacion | None:
        raise NotImplementedError

    @abstractmethod
    def guardar(self, plan: PlanAlimentacion) -> PlanAlimentacion:
        """Reemplaza el plan anterior del paquete, si lo había."""
        raise NotImplementedError

    def tiene_plan(self, id_paquete: int) -> bool:
        return self.obtener(id_paquete) is not None
