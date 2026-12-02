from dataclasses import dataclass


MENSAJE_PROGRESO = "Consulta del progreso del trayecto exitosa"


@dataclass(frozen=True)
class ProgresoTrayectoData:
    id_ruta: int
    fecha: str  # YYYY-MM-DD
    hora_inicio: str  # HH:MM
    hora_fin: str
    hora_consulta: str
    porcentaje_avance: float
    paradas_completadas: int
    total_paradas: int
    estado_viaje: str


@dataclass(frozen=True)
class ProgresoTrayectoResponse:
    mensaje: str
    data: ProgresoTrayectoData
    success: bool = True
