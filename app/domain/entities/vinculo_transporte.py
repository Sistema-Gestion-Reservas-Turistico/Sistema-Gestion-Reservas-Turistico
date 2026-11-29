from dataclasses import dataclass
from datetime import date


ESTADO_VINCULO_ASIGNADO = "ASIGNADO"


@dataclass(frozen=True)
class VinculoTransporte:
    """Ruta y vehículo asignados a un paquete turístico (HU-47)."""

    id_vinculo: int
    id_paquete: int
    id_ruta: int
    id_vehiculo: int
    fecha_inicio: date
    fecha_fin: date
    estado_vinculo: str = ESTADO_VINCULO_ASIGNADO

    @property
    def vigente(self) -> bool:
        return self.estado_vinculo == ESTADO_VINCULO_ASIGNADO

    def ocupa_vehiculo_entre(self, inicio: date, fin: date) -> bool:
        """True si el vínculo vigente se cruza con [inicio, fin] (ambos incluidos).

        Un viaje que termina el 8 y otro que empieza el 8 se cruzan: el
        vehículo no puede estar en los dos ese día.
        """
        return self.vigente and self.fecha_inicio <= fin and inicio <= self.fecha_fin
