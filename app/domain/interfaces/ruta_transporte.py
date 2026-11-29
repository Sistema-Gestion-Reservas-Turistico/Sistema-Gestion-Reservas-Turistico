from abc import ABC, abstractmethod
from collections.abc import Sequence

from app.domain.entities.ruta_transporte import ParadaRuta, RutaTransporte, Vehiculo
from app.domain.models.mapa_ruta import TrazadoRuta


class RutaTransporteRepository(ABC):
    @abstractmethod
    def obtener_por_id(self, id_ruta: int) -> RutaTransporte | None:
        raise NotImplementedError

    @abstractmethod
    def crear_si_no_existe(self, ruta: RutaTransporte) -> RutaTransporte:
        raise NotImplementedError


class VehiculoRepository(ABC):
    @abstractmethod
    def obtener_por_id(self, id_vehiculo: int) -> Vehiculo | None:
        raise NotImplementedError

    @abstractmethod
    def crear_si_no_existe(self, vehiculo: Vehiculo) -> Vehiculo:
        raise NotImplementedError

    @abstractmethod
    def registrar(self, vehiculo: Vehiculo) -> Vehiculo:
        """Asigna el id y guarda. Lanza ``PlacaDuplicadaError`` si la placa existe."""
        raise NotImplementedError


class ProveedorMapas(ABC):
    """Puerto hacia API_GoogleMaps (TEC-05).

    La llave del proveedor vive solo en el adaptador del backend; el
    frontend recibe únicamente la url_mapa ya construida.
    """

    @abstractmethod
    def trazar_ruta(self, paradas: Sequence[ParadaRuta]) -> TrazadoRuta:
        """Calcula el trazado de las paradas en el orden dado.

        Lanza ``ProveedorMapasNoDisponibleError`` si el proveedor no responde.
        """
        raise NotImplementedError
