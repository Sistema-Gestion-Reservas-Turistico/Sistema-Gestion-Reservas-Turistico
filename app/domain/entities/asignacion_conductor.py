from dataclasses import dataclass
from datetime import date


ESTADO_ASIGNACION_CONDUCTOR = "ASIGNADO"


@dataclass(frozen=True)
class AsignacionConductor:
    """Conductor responsable de un vehículo en un rango de fechas (HU-22)."""

    id_asignacion: int
    id_vehiculo: int
    id_conductor: int
    fecha_inicio: date
    fecha_fin: date
    estado_asignacion: str = ESTADO_ASIGNACION_CONDUCTOR

    def se_cruza_con(self, inicio: date, fin: date) -> bool:
        """True si comparten al menos un día (ambos extremos incluidos)."""
        return self.fecha_inicio <= fin and inicio <= self.fecha_fin

    def mismo_vehiculo_y_rango(self, otra: "AsignacionConductor") -> bool:
        return (
            self.id_vehiculo == otra.id_vehiculo
            and self.fecha_inicio == otra.fecha_inicio
            and self.fecha_fin == otra.fecha_fin
        )
