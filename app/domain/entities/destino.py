from dataclasses import dataclass, field
from datetime import date


ESTADO_DESTINO_ABIERTO = "ABIERTO"
ESTADOS_DESTINO = ("ABIERTO", "RESTRINGIDO", "CERRADO")


@dataclass(frozen=True)
class AvisoDestino:
    """Restricción o alerta registrada por el administrador (NEW-01).

    Sin ``vigente_desde`` rige desde siempre; sin ``vigente_hasta``, hasta
    que se retire. Ambas fechas se incluyen en la vigencia.
    """

    id_aviso: int
    tipo: str
    mensaje: str
    vigente_desde: date | None = None
    vigente_hasta: date | None = None

    def vigente_en(self, dia: date) -> bool:
        return (self.vigente_desde is None or self.vigente_desde <= dia) and (
            self.vigente_hasta is None or dia <= self.vigente_hasta
        )


@dataclass(frozen=True)
class ActividadDestino:
    id: int
    nombre: str


@dataclass(frozen=True)
class Destino:
    id_destino: int
    nombre: str
    id_municipio: int
    latitud: float | None = None
    longitud: float | None = None
    estado_coordenadas: str = "PENDIENTES"
    descripcion: str = ""
    tipos_turismo: list[str] = field(default_factory=list)
    actividades: list[ActividadDestino] = field(default_factory=list)
    imagen_principal_url: str | None = None
    activo: bool = True
    estado_destino: str = ESTADO_DESTINO_ABIERTO
    avisos: tuple[AvisoDestino, ...] = ()

    def avisos_vigentes(self, dia: date) -> list[AvisoDestino]:
        """Avisos cuya vigencia incluye ``dia``; ni vencidos ni futuros."""
        return sorted(
            (aviso for aviso in self.avisos if aviso.vigente_en(dia)),
            key=lambda aviso: (aviso.vigente_desde or date.min, aviso.id_aviso),
        )