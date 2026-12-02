from abc import ABC, abstractmethod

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
    """Puerto hacia el plan de alimentación del paquete (HU-49).

    HU-49 aún no existe; mientras tanto solo responde si el paquete tiene
    plan, que es lo que necesita NEW-07 para exigir ``costo_alimentacion``.
    """

    @abstractmethod
    def tiene_plan(self, id_paquete: int) -> bool:
        raise NotImplementedError

    @abstractmethod
    def registrar_plan(self, id_paquete: int) -> None:
        raise NotImplementedError
