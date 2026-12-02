"""Adaptador de API_INT_DispoVehiculo dentro del mismo backend.

Mientras Transporte no sea un servicio aparte, la disponibilidad se calcula
con los datos guardados: el vehículo está libre si existe, está ACTIVO
(HU-23), no tiene vencido un documento obligatorio (HU-24) y ningún
vínculo vigente se cruza con las fechas pedidas. Si
Transporte se separa, basta con otro adaptador que llame a
GET /api/internal/transporte/dispo.
"""

from collections.abc import Callable
from datetime import date

from app.domain.entities.documento_vehiculo import TIPOS_DOCUMENTO_OBLIGATORIOS
from app.domain.entities.ruta_transporte import ESTADO_VEHICULO_ACTIVO
from app.domain.interfaces.documento_vehiculo import DocumentoVehiculoRepository
from app.domain.interfaces.ruta_transporte import VehiculoRepository
from app.domain.interfaces.vinculo_transporte import (
    DisponibilidadVehiculoService,
    VinculoTransporteRepository,
)


class DisponibilidadVehiculoInterna(DisponibilidadVehiculoService):
    def __init__(
        self,
        vinculos: VinculoTransporteRepository,
        vehiculos: VehiculoRepository,
        documentos: DocumentoVehiculoRepository | None = None,
        hoy: Callable[[], date] | None = None,
    ) -> None:
        self._vinculos = vinculos
        self._vehiculos = vehiculos
        self._documentos = documentos
        self._hoy = hoy or date.today

    def esta_disponible(self, id_vehiculo: int, fecha_inicio: date, fecha_fin: date) -> bool:
        vehiculo = self._vehiculos.obtener_por_id(id_vehiculo)
        if vehiculo is None or vehiculo.estado != ESTADO_VEHICULO_ACTIVO:
            return False
        if self._tiene_obligatorio_vencido(id_vehiculo):
            return False
        return not any(
            vinculo.ocupa_vehiculo_entre(fecha_inicio, fecha_fin)
            for vinculo in self._vinculos.listar_por_vehiculo(id_vehiculo)
        )

    def _tiene_obligatorio_vencido(self, id_vehiculo: int) -> bool:
        """SOAT o revisión técnico-mecánica registrados y ninguno sin vencer.

        Un vehículo sin documentos registrados no se bloquea: los documentos
        se van cargando (HU-24) y no deben dejar sin transporte lo existente.
        """
        if self._documentos is None:
            return False
        hoy = self._hoy()
        documentos = self._documentos.listar_por_vehiculo(id_vehiculo)
        for tipo in TIPOS_DOCUMENTO_OBLIGATORIOS:
            del_tipo = [d for d in documentos if d.tipo_documento == tipo]
            if del_tipo and all(d.vencido_en(hoy) for d in del_tipo):
                return True
        return False
