from dataclasses import replace
from threading import Lock

from app.domain.entities.asignacion_conductor import AsignacionConductor
from app.domain.exceptions.asignacion_conductor import (
    ConductorNoDisponibleError,
    VehiculoConOtroConductorError,
)
from app.domain.interfaces.asignacion_conductor import AsignacionConductorRepository


class InMemoryAsignacionConductorRepository(AsignacionConductorRepository):
    def __init__(self) -> None:
        self._asignaciones: dict[int, AsignacionConductor] = {}
        self._siguiente_id = 1
        self._lock = Lock()

    def registrar(self, asignacion: AsignacionConductor) -> AsignacionConductor:
        with self._lock:
            # Revisar y guardar bajo el mismo lock: dos solicitudes simultáneas
            # no pueden darle al conductor dos vehículos el mismo día.
            reemplazada = next(
                (a for a in self._asignaciones.values() if a.mismo_vehiculo_y_rango(asignacion)),
                None,
            )
            otras = [a for a in self._asignaciones.values() if a is not reemplazada]
            inicio, fin = asignacion.fecha_inicio, asignacion.fecha_fin

            if any(
                a.id_conductor == asignacion.id_conductor and a.se_cruza_con(inicio, fin)
                for a in otras
            ):
                raise ConductorNoDisponibleError()
            if any(
                a.id_vehiculo == asignacion.id_vehiculo and a.se_cruza_con(inicio, fin)
                for a in otras
            ):
                raise VehiculoConOtroConductorError()

            if reemplazada is not None:
                guardada = replace(asignacion, id_asignacion=reemplazada.id_asignacion)
            else:
                guardada = replace(asignacion, id_asignacion=self._siguiente_id)
                self._siguiente_id += 1
            self._asignaciones[guardada.id_asignacion] = guardada
            return guardada

    def listar_por_conductor(self, id_conductor: int) -> list[AsignacionConductor]:
        with self._lock:
            return [a for a in self._asignaciones.values() if a.id_conductor == id_conductor]

    def listar_por_vehiculo(self, id_vehiculo: int) -> list[AsignacionConductor]:
        with self._lock:
            return [a for a in self._asignaciones.values() if a.id_vehiculo == id_vehiculo]
