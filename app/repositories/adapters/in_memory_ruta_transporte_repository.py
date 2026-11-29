from dataclasses import replace
from threading import Lock

from app.domain.entities.ruta_transporte import RutaTransporte, Vehiculo
from app.domain.exceptions.vehiculo import PlacaDuplicadaError
from app.domain.interfaces.ruta_transporte import (
    RutaTransporteRepository,
    VehiculoRepository,
)


class InMemoryRutaTransporteRepository(RutaTransporteRepository):
    def __init__(self) -> None:
        self._rutas: dict[int, RutaTransporte] = {}
        self._lock = Lock()

    def obtener_por_id(self, id_ruta: int) -> RutaTransporte | None:
        with self._lock:
            return self._rutas.get(id_ruta)

    def crear_si_no_existe(self, ruta: RutaTransporte) -> RutaTransporte:
        with self._lock:
            return self._rutas.setdefault(ruta.id_ruta, ruta)


class InMemoryVehiculoRepository(VehiculoRepository):
    def __init__(self) -> None:
        self._vehiculos: dict[int, Vehiculo] = {}
        self._lock = Lock()

    def obtener_por_id(self, id_vehiculo: int) -> Vehiculo | None:
        with self._lock:
            return self._vehiculos.get(id_vehiculo)

    def crear_si_no_existe(self, vehiculo: Vehiculo) -> Vehiculo:
        with self._lock:
            return self._vehiculos.setdefault(vehiculo.id_vehiculo, vehiculo)

    def registrar(self, vehiculo: Vehiculo) -> Vehiculo:
        with self._lock:
            # Verificar y guardar bajo el mismo lock evita placas repetidas
            # por solicitudes simultáneas (como un índice único en BD).
            if any(v.tiene_misma_placa(vehiculo) for v in self._vehiculos.values()):
                raise PlacaDuplicadaError()
            siguiente_id = max(self._vehiculos, default=0) + 1
            registrado = replace(vehiculo, id_vehiculo=siguiente_id)
            self._vehiculos[siguiente_id] = registrado
            return registrado
