from abc import ABC, abstractmethod
from datetime import date

from app.domain.entities.documento_vehiculo import DocumentoVehiculo


class DocumentoVehiculoRepository(ABC):
    @abstractmethod
    def registrar(self, documento: DocumentoVehiculo, hoy: date, dias_alerta: int) -> DocumentoVehiculo:
        """Asigna el id y guarda, de forma atómica.

        Lanza ``DocumentoVigenteDuplicadoError`` si el vehículo ya tiene un
        documento del mismo tipo en estado VIGENTE.
        """
        raise NotImplementedError

    @abstractmethod
    def listar_por_vehiculo(self, id_vehiculo: int) -> list[DocumentoVehiculo]:
        raise NotImplementedError

    @abstractmethod
    def listar(self) -> list[DocumentoVehiculo]:
        raise NotImplementedError

    @abstractmethod
    def marcar_alerta_enviada(self, id_documento: int) -> None:
        raise NotImplementedError
