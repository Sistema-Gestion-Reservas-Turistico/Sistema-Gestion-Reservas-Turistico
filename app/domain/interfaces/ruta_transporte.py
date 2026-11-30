from abc import ABC, abstractmethod
from collections.abc import Sequence
from datetime import datetime

from app.domain.entities.ruta_transporte import ParadaRuta, RutaTransporte, Vehiculo
from app.domain.models.mapa_ruta import TrazadoRuta


class RutaTransporteRepository(ABC):
    @abstractmethod
    def obtener_por_id(self, id_ruta: int) -> RutaTransporte | None:
        raise NotImplementedError

    @abstractmethod
    def crear_si_no_existe(self, ruta: RutaTransporte) -> RutaTransporte:
        raise NotImplementedError

    @abstractmethod
    def crear(self, ruta: RutaTransporte) -> RutaTransporte:
        """Asigna el id y guarda.

        Lanza ``RutaDuplicadaError`` si ya hay una ruta con el mismo nombre
        para el destino.
        """
        raise NotImplementedError

    @abstractmethod
    def actualizar(self, ruta: RutaTransporte) -> RutaTransporte:
        """Reemplaza los datos conservando el id.

        Lanza ``RutaNoEncontradaError`` o ``RutaDuplicadaError``.
        """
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

    @abstractmethod
    def actualizar_estado(
        self,
        id_vehiculo: int,
        estado: str,
        motivo: str | None,
        fecha_actualizacion: datetime,
    ) -> Vehiculo | None:
        """Cambia el estado operativo (HU-23). None si el vehículo no existe."""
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
