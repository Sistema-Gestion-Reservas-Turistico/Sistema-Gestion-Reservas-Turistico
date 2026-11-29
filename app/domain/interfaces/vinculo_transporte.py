from abc import ABC, abstractmethod
from datetime import date

from app.domain.entities.vinculo_transporte import VinculoTransporte


class VinculoTransporteRepository(ABC):
    @abstractmethod
    def crear(self, vinculo: VinculoTransporte) -> VinculoTransporte:
        """Asigna el id y guarda, de forma atómica.

        Lanza ``VinculoDuplicadoError`` si el vehículo ya está en el paquete
        y ``VehiculoNoDisponibleError`` si otro vínculo vigente lo ocupa en
        esas fechas (protege contra dos solicitudes simultáneas).
        """
        raise NotImplementedError

    @abstractmethod
    def listar_por_vehiculo(self, id_vehiculo: int) -> list[VinculoTransporte]:
        raise NotImplementedError

    @abstractmethod
    def listar_por_paquete(self, id_paquete: int) -> list[VinculoTransporte]:
        raise NotImplementedError


class DisponibilidadVehiculoService(ABC):
    """Puerto hacia Transporte: API_INT_DispoVehiculo.

    Equivale a GET /api/internal/transporte/dispo. Lanza cualquier excepción
    si Transporte no responde; el caso de uso la convierte en 503.
    """

    @abstractmethod
    def esta_disponible(self, id_vehiculo: int, fecha_inicio: date, fecha_fin: date) -> bool:
        raise NotImplementedError
