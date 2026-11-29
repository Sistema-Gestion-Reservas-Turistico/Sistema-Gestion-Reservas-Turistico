"""Adaptador de API_INT_DispoVehiculo dentro del mismo backend.

Mientras Transporte no sea un servicio aparte, la disponibilidad se calcula
con los vínculos de transporte guardados: el vehículo está libre si ningún
vínculo vigente se cruza con las fechas pedidas. Si Transporte se separa,
basta con otro adaptador que llame a GET /api/internal/transporte/dispo.
"""

from datetime import date

from app.domain.interfaces.vinculo_transporte import (
    DisponibilidadVehiculoService,
    VinculoTransporteRepository,
)


class DisponibilidadVehiculoInterna(DisponibilidadVehiculoService):
    def __init__(self, vinculos: VinculoTransporteRepository) -> None:
        self._vinculos = vinculos

    def esta_disponible(self, id_vehiculo: int, fecha_inicio: date, fecha_fin: date) -> bool:
        return not any(
            vinculo.ocupa_vehiculo_entre(fecha_inicio, fecha_fin)
            for vinculo in self._vinculos.listar_por_vehiculo(id_vehiculo)
        )
