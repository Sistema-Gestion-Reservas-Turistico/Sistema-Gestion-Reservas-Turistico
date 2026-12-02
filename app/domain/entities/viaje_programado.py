"""Viaje programado de una ruta en una fecha (HU-30).

Versión mínima mientras no exista la historia que programa los viajes: la
hora de fin es la llegada estimada del viaje y puede ser posterior a la
última parada (p. ej. el regreso). El avance se mide por hora programada,
no por GPS.
"""

from dataclasses import dataclass
from datetime import date, datetime, time


ESTADO_VIAJE_PROGRAMADO = "PROGRAMADO"
ESTADO_VIAJE_EN_CURSO = "EN_CURSO"
ESTADO_VIAJE_FINALIZADO = "FINALIZADO"


@dataclass(frozen=True)
class ViajeProgramado:
    id_ruta: int
    fecha: date
    hora_inicio: time
    hora_fin: time

    def inicio(self, zona) -> datetime:
        return datetime.combine(self.fecha, self.hora_inicio, tzinfo=zona)

    def fin(self, zona) -> datetime:
        return datetime.combine(self.fecha, self.hora_fin, tzinfo=zona)

    def porcentaje_en(self, ahora: datetime) -> float:
        """(ahora - inicio) / (fin - inicio), limitado entre 0 y 100, con un decimal."""
        inicio, fin = self.inicio(ahora.tzinfo), self.fin(ahora.tzinfo)
        duracion = (fin - inicio).total_seconds()
        if duracion <= 0:
            return 100.0 if ahora >= inicio else 0.0
        avance = (ahora - inicio).total_seconds() / duracion * 100
        return round(min(100.0, max(0.0, avance)), 1)

    def estado_en(self, ahora: datetime) -> str:
        if ahora < self.inicio(ahora.tzinfo):
            return ESTADO_VIAJE_PROGRAMADO
        if ahora < self.fin(ahora.tzinfo):
            return ESTADO_VIAJE_EN_CURSO
        return ESTADO_VIAJE_FINALIZADO
