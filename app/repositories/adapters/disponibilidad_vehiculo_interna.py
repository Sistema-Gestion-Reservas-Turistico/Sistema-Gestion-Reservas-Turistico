"""Adaptador de API_INT_DispoVehiculo dentro del mismo backend.

Mientras Transporte no sea un servicio aparte, la disponibilidad se calcula
con los datos guardados: el vehículo está libre si existe, está ACTIVO
(HU-23) y ningún vínculo vigente se cruza con las fechas pedidas. Si
Transporte se separa, basta con otro adaptador que llame a
GET /api/internal/transporte/dispo.
"""

from datetime import date

from app.domain.entities.ruta_transporte import ESTADO_VEHICULO_ACTIVO
from app.domain.interfaces.ruta_transporte import VehiculoRepository
from app.domain.interfaces.vinculo_transporte import (
    DisponibilidadVehiculoService,
    VinculoTransporteRepository,
)


class DisponibilidadVehiculoInterna(DisponibilidadVehiculoService):
    def __init__(
        self, vinculos: VinculoTransporteRepository, vehiculos: VehiculoRepository
    ) -> None:
        self._vinculos = vinculos
        self._vehiculos = vehiculos

    def esta_disponible(self, id_vehiculo: int, fecha_inicio: date, fecha_fin: date) -> bool:
        vehiculo = self._vehiculos.obtener_por_id(id_vehiculo)
        if vehiculo is None or vehiculo.estado != ESTADO_VEHICULO_ACTIVO:
            return False
        return not any(
            vinculo.ocupa_vehiculo_entre(fecha_inicio, fecha_fin)
            for vinculo in self._vinculos.listar_por_vehiculo(id_vehiculo)
        )
