from dataclasses import replace
from threading import Lock

from app.domain.entities.asignacion_alojamiento import (
    AsignacionAlojamiento,
    habitaciones_ocupadas,
)
from app.domain.exceptions.asignacion_alojamiento import HabitacionesNoDisponiblesError
from app.domain.interfaces.asignacion_alojamiento import AsignacionAlojamientoRepository


class InMemoryAsignacionAlojamientoRepository(AsignacionAlojamientoRepository):
    def __init__(self) -> None:
        self._asignaciones: dict[int, AsignacionAlojamiento] = {}
        self._siguiente_id = 1
        self._lock = Lock()

    def crear(
        self, asignacion: AsignacionAlojamiento, habitaciones_del_tipo: int
    ) -> AsignacionAlojamiento:
        with self._lock:
            # Verificar y guardar bajo el mismo lock: dos solicitudes
            # simultáneas no pueden tomar las mismas habitaciones.
            ocupadas = habitaciones_ocupadas(
                [a for a in self._asignaciones.values() if a.id_alojamiento == asignacion.id_alojamiento],
                asignacion.tipo_habitacion,
                asignacion.fecha_ingreso,
                asignacion.fecha_salida,
            )
            if ocupadas + asignacion.cantidad_habitaciones > habitaciones_del_tipo:
                raise HabitacionesNoDisponiblesError()
            creada = replace(asignacion, id_asignacion=self._siguiente_id)
            self._asignaciones[creada.id_asignacion] = creada
            self._siguiente_id += 1
            return creada

    def actualizar(
        self, asignacion: AsignacionAlojamiento, habitaciones_del_tipo: int | None
    ) -> AsignacionAlojamiento:
        with self._lock:
            if habitaciones_del_tipo is not None:
                ocupadas = habitaciones_ocupadas(
                    [
                        a for a in self._asignaciones.values()
                        if a.id_alojamiento == asignacion.id_alojamiento
                        and a.id_asignacion != asignacion.id_asignacion
                    ],
                    asignacion.tipo_habitacion,
                    asignacion.fecha_ingreso,
                    asignacion.fecha_salida,
                )
                if ocupadas + asignacion.cantidad_habitaciones > habitaciones_del_tipo:
                    raise HabitacionesNoDisponiblesError()
            self._asignaciones[asignacion.id_asignacion] = asignacion
            return asignacion

    def listar_por_alojamiento(self, id_alojamiento: int) -> list[AsignacionAlojamiento]:
        with self._lock:
            return [a for a in self._asignaciones.values() if a.id_alojamiento == id_alojamiento]

    def listar_por_paquete(self, id_paquete: int) -> list[AsignacionAlojamiento]:
        with self._lock:
            return [a for a in self._asignaciones.values() if a.id_paquete == id_paquete]
