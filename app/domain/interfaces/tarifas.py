from abc import ABC, abstractmethod
from decimal import Decimal


class TarifaTransporteRepository(ABC):
    """Tarifas de transporte (NEW-07): valor por día de cada vehículo.

    La tarifa de alojamiento es el ``precio_noche`` registrado en NEW-02.
    """

    @abstractmethod
    def obtener_tarifa_dia(self, id_vehiculo: int) -> Decimal | None:
        raise NotImplementedError

    @abstractmethod
    def definir_tarifa_dia(self, id_vehiculo: int, valor: Decimal) -> None:
        raise NotImplementedError
