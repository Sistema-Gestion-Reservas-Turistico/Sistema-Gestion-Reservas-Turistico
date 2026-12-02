"""Asignación de alojamiento de demostración para HU-40.

El paquete 301 tiene 5 habitaciones DOBLES en el hotel 27 durante sus fechas,
para poder cambiarlo al 31 como en el Caso 1. Es un dato de demostración: no
pasa por las reglas de HU-48 (el 301 ya está publicado). Es idempotente.
"""

from app.domain.entities.asignacion_alojamiento import AsignacionAlojamiento
from app.domain.interfaces.asignacion_alojamiento import AsignacionAlojamientoRepository
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository


class CargarAsignacionesAlojamientoDemostracion:
    def __init__(
        self, paquetes: PaqueteTuristicoRepository, asignaciones: AsignacionAlojamientoRepository
    ) -> None:
        self._paquetes = paquetes
        self._asignaciones = asignaciones

    def ejecutar(self) -> None:
        paquete = self._paquetes.obtener_por_id(301)
        if paquete is None or self._asignaciones.listar_por_paquete(301):
            return
        self._asignaciones.crear(
            AsignacionAlojamiento(
                id_asignacion=0,
                id_paquete=301,
                id_alojamiento=27,
                tipo_habitacion="DOBLE",
                cantidad_habitaciones=5,
                fecha_ingreso=paquete.fecha_inicio,
                fecha_salida=paquete.fecha_fin,
            ),
            habitaciones_del_tipo=20,  # DOBLES del hotel 27
        )
