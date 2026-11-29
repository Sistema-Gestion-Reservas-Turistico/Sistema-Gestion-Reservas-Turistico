from dataclasses import replace
from threading import Lock

from app.domain.entities.vinculo_transporte import VinculoTransporte
from app.domain.exceptions.vinculo_transporte import (
    VehiculoNoDisponibleError,
    VinculoDuplicadoError,
)
from app.domain.interfaces.vinculo_transporte import VinculoTransporteRepository


class InMemoryVinculoTransporteRepository(VinculoTransporteRepository):
    def __init__(self) -> None:
        self._vinculos: dict[int, VinculoTransporte] = {}
        self._siguiente_id = 1
        self._lock = Lock()

    def crear(self, vinculo: VinculoTransporte) -> VinculoTransporte:
        with self._lock:
            # Verificar y guardar bajo el mismo lock: dos solicitudes
            # simultáneas no pueden reservar el mismo vehículo.
            mismos_vehiculo = [
                v for v in self._vinculos.values()
                if v.vigente and v.id_vehiculo == vinculo.id_vehiculo
            ]
            if any(v.id_paquete == vinculo.id_paquete for v in mismos_vehiculo):
                raise VinculoDuplicadoError()
            if any(
                v.ocupa_vehiculo_entre(vinculo.fecha_inicio, vinculo.fecha_fin)
                for v in mismos_vehiculo
            ):
                raise VehiculoNoDisponibleError()
            creado = replace(vinculo, id_vinculo=self._siguiente_id)
            self._vinculos[creado.id_vinculo] = creado
            self._siguiente_id += 1
            return creado

    def listar_por_vehiculo(self, id_vehiculo: int) -> list[VinculoTransporte]:
        with self._lock:
            return [v for v in self._vinculos.values() if v.id_vehiculo == id_vehiculo]

    def listar_por_paquete(self, id_paquete: int) -> list[VinculoTransporte]:
        with self._lock:
            return [v for v in self._vinculos.values() if v.id_paquete == id_paquete]
