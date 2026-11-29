"""Adaptador de API_INT_DispoHotel dentro del mismo backend.

Mientras Alojamiento no sea un servicio aparte, las habitaciones libres se
calculan con el inventario del alojamiento (NEW-02) menos las ya asignadas
a paquetes en esas noches. Si Alojamiento se separa, basta con otro
adaptador que llame a GET /api/internal/alojamiento/dispo.
"""

from datetime import date

from app.domain.entities.asignacion_alojamiento import habitaciones_ocupadas
from app.domain.interfaces.alojamiento import AlojamientoRepository
from app.domain.interfaces.asignacion_alojamiento import (
    AsignacionAlojamientoRepository,
    DisponibilidadHotelService,
)


class DisponibilidadHotelInterna(DisponibilidadHotelService):
    def __init__(
        self,
        alojamientos: AlojamientoRepository,
        asignaciones: AsignacionAlojamientoRepository,
    ) -> None:
        self._alojamientos = alojamientos
        self._asignaciones = asignaciones

    def habitaciones_libres(
        self,
        id_alojamiento: int,
        tipo_habitacion: str,
        fecha_ingreso: date,
        fecha_salida: date,
    ) -> int:
        alojamiento = self._alojamientos.obtener_por_id(id_alojamiento)
        if alojamiento is None:
            return 0
        total = sum(
            h.cantidad for h in alojamiento.habitaciones if h.tipo_habitacion == tipo_habitacion
        )
        ocupadas = habitaciones_ocupadas(
            self._asignaciones.listar_por_alojamiento(id_alojamiento),
            tipo_habitacion,
            fecha_ingreso,
            fecha_salida,
        )
        return max(total - ocupadas, 0)
