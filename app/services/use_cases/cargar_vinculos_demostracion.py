"""Vínculo de transporte de demostración para HU-28.

El paquete publicado 301 (reserva demo 9001) usa la ruta 45, que en HU-26 ya
está asignada al vehículo 2. Su primera parada, la Terminal de Armenia, es
el punto de abordaje (07:00).

Se usa el vehículo 2 y no el 1 para que el conductor demo pueda seguir
inactivando el vehículo 1 en HU-23 (un viaje programado lo impediría). Es un
dato de demostración: no pasa por las reglas de HU-25. Es idempotente.
"""

from app.domain.entities.vinculo_transporte import VinculoTransporte
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.domain.interfaces.vinculo_transporte import VinculoTransporteRepository


class CargarVinculosDemostracion:
    def __init__(
        self, paquetes: PaqueteTuristicoRepository, vinculos: VinculoTransporteRepository
    ) -> None:
        self._paquetes = paquetes
        self._vinculos = vinculos

    def ejecutar(self) -> None:
        paquete = self._paquetes.obtener_por_id(301)
        if paquete is None or self._vinculos.listar_por_paquete(301):
            return
        self._vinculos.crear(
            VinculoTransporte(
                id_vinculo=0,
                id_paquete=301,
                id_ruta=45,
                id_vehiculo=2,
                fecha_inicio=paquete.fecha_inicio,
                fecha_fin=paquete.fecha_fin,
            )
        )
