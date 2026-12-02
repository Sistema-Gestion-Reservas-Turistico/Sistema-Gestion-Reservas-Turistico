from dataclasses import dataclass, field


MENSAJE_FICHA_ALOJAMIENTO = "Consulta de ficha del alojamiento exitosa"


@dataclass(frozen=True)
class FichaAlojamientoData:
    id_alojamiento: int
    nombre: str
    descripcion: str
    direccion: str
    municipio: str
    departamento: str
    servicios: list[str] = field(default_factory=list)  # códigos de SERVICIO_ALOJAMIENTO (NEW-02)
    imagenes: list[str] = field(default_factory=list)
    total_habitaciones: int = 0


@dataclass(frozen=True)
class FichaAlojamientoResponse:
    mensaje: str
    data: FichaAlojamientoData
    success: bool = True
