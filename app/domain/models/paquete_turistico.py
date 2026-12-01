from dataclasses import dataclass

from app.domain.entities.paquete_turistico import PaqueteTuristico


# Claves de las categorías de parámetros usadas por los paquetes.
TIPO_TURISMO = "TIPO_TURISMO"
NIVEL_EXIGENCIA = "NIVEL_EXIGENCIA"


@dataclass(frozen=True)
class RecomendacionCreate:
    tipo: str | None = None
    descripcion: str | None = None


@dataclass(frozen=True)
class EstructurarPaqueteCreate:
    """Datos tal como llegan del formulario.

    Todos son opcionales para que el caso de uso valide cada campo y
    responda con un mensaje que indique cuál falló.
    """

    nombre: str | None = None
    descripcion: str | None = None
    id_destino: int | None = None
    categoria: str | None = None
    nivel_exigencia: str | None = None
    fecha_inicio: str | None = None
    fecha_fin: str | None = None
    cupo_maximo: int | None = None
    condiciones: str | None = None
    recomendaciones: list[RecomendacionCreate] | None = None  # opcional (HU-53)


@dataclass(frozen=True)
class PaqueteTuristicoData:
    id_paquete: int
    nombre: str
    id_destino: int
    categoria: str
    nivel_exigencia: str
    fecha_inicio: str
    fecha_fin: str
    duracion_dias: int
    cupo_maximo: int
    estado: str


@dataclass(frozen=True)
class EstructurarPaqueteResponse:
    mensaje: str
    data: PaqueteTuristicoData
    success: bool = True

    @classmethod
    def desde_paquete(cls, paquete: PaqueteTuristico) -> "EstructurarPaqueteResponse":
        return cls(
            mensaje="Paquete turístico estructurado exitosamente",
            data=PaqueteTuristicoData(
                id_paquete=paquete.id_paquete,
                nombre=paquete.nombre,
                id_destino=paquete.id_destino,
                categoria=paquete.categoria,
                nivel_exigencia=paquete.nivel_exigencia,
                fecha_inicio=paquete.fecha_inicio.isoformat(),
                fecha_fin=paquete.fecha_fin.isoformat(),
                duracion_dias=paquete.duracion_dias,
                cupo_maximo=paquete.cupo_maximo,
                estado=paquete.estado,
            ),
        )
