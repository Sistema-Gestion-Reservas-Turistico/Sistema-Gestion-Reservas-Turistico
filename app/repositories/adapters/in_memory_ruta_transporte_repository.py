from dataclasses import replace
from datetime import datetime
from threading import Lock

from app.domain.entities.ruta_transporte import RutaTransporte, Vehiculo
from app.domain.exceptions.mapa_ruta import RutaNoEncontradaError
from app.domain.exceptions.ruta_transporte import RutaDuplicadaError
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

    def crear(self, ruta: RutaTransporte) -> RutaTransporte:
        with self._lock:
            # Verificar y guardar bajo el mismo lock evita duplicados por
            # solicitudes simultáneas (como un índice único en BD).
            self._verificar_unica(ruta)
            siguiente_id = max(self._rutas, default=0) + 1
            creada = replace(ruta, id_ruta=siguiente_id)
            self._rutas[siguiente_id] = creada
            return creada

    def actualizar(self, ruta: RutaTransporte) -> RutaTransporte:
        with self._lock:
            if ruta.id_ruta not in self._rutas:
                raise RutaNoEncontradaError()
            self._verificar_unica(ruta)
            self._rutas[ruta.id_ruta] = ruta
            return ruta

    def _verificar_unica(self, ruta: RutaTransporte) -> None:
        if any(
            existente.id_ruta != ruta.id_ruta
            and existente.tiene_mismo_nombre_y_destino(ruta)
            for existente in self._rutas.values()
        ):
            raise RutaDuplicadaError()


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

    def actualizar_estado(
        self,
        id_vehiculo: int,
        estado: str,
        motivo: str | None,
        fecha_actualizacion: datetime,
    ) -> Vehiculo | None:
        with self._lock:
            vehiculo = self._vehiculos.get(id_vehiculo)
            if vehiculo is None:
                return None
            actualizado = replace(
                vehiculo,
                estado=estado,
                motivo_estado=motivo,
                fecha_actualizacion_estado=fecha_actualizacion,
            )
            self._vehiculos[id_vehiculo] = actualizado
            return actualizado
