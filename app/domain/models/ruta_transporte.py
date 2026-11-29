from dataclasses import dataclass

from app.domain.entities.ruta_transporte import RutaTransporte


MENSAJE_RUTA_REGISTRADA = "Ruta registrada exitosamente"
MENSAJE_RUTA_ACTUALIZADA = "Ruta actualizada exitosamente"


@dataclass(frozen=True)
class ParadaCreate:
    orden: int | None = None
    nombre: str | None = None
    tipo_parada: str | None = None
    latitud: float | None = None
    longitud: float | None = None
    hora_programada: str | None = None
    es_punto_abordaje: bool | None = None


@dataclass(frozen=True)
class RutaCreate:
    """Datos tal como llegan (crear o editar); el caso de uso los valida."""

    nombre: str | None = None
    id_destino: int | None = None
    paradas: list[ParadaCreate] | None = None


@dataclass(frozen=True)
class RutaData:
    id_ruta: int
    nombre: str
    id_destino: int
    total_paradas: int
    puntos_abordaje: int
    estado: str

    @classmethod
    def desde_ruta(cls, ruta: RutaTransporte) -> "RutaData":
        return cls(
            id_ruta=ruta.id_ruta,
            nombre=ruta.nombre,
            id_destino=ruta.id_destino,
            total_paradas=ruta.total_paradas,
            puntos_abordaje=ruta.puntos_abordaje,
            estado=ruta.estado,
        )


@dataclass(frozen=True)
class RutaResponse:
    mensaje: str
    data: RutaData
    success: bool = True
