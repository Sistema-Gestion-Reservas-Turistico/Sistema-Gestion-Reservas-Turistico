from dataclasses import dataclass

from app.domain.entities.destino import Destino


@dataclass(frozen=True)
class RegistrarCoordenadasDestinoCreate:
    latitud: float
    longitud: float


@dataclass(frozen=True)
class CoordenadasDestinoData:
    id_destino: int
    nombre: str
    id_municipio: int
    latitud: float
    longitud: float
    estado_coordenadas: str


@dataclass(frozen=True)
class RegistrarCoordenadasDestinoResponse:
    mensaje: str
    data: CoordenadasDestinoData
    success: bool = True

    @classmethod
    def desde_destino(cls, destino: Destino) -> "RegistrarCoordenadasDestinoResponse":
        if destino.latitud is None or destino.longitud is None:
            raise ValueError("El destino no tiene coordenadas registradas")
        return cls(
            mensaje="Coordenadas del destino registradas exitosamente",
            data=CoordenadasDestinoData(
                id_destino=destino.id_destino,
                nombre=destino.nombre,
                id_municipio=destino.id_municipio,
                latitud=destino.latitud,
                longitud=destino.longitud,
                estado_coordenadas=destino.estado_coordenadas,
            ),
        )


# ── NEW-01: registro y edición de destinos ──────────────────────────────

MENSAJE_DESTINO_REGISTRADO = "Destino registrado exitosamente"
MENSAJE_DESTINO_ACTUALIZADO = "Destino actualizado exitosamente"


@dataclass(frozen=True)
class AvisoDestinoCreate:
    tipo: str | None = None
    mensaje: str | None = None
    vigente_desde: str | None = None
    vigente_hasta: str | None = None


@dataclass(frozen=True)
class DestinoCreate:
    """Datos tal como llegan (crear o editar); el validador los revisa."""

    nombre: str | None = None
    descripcion: str | None = None
    id_municipio: int | None = None
    tipos_turismo: list[str] | None = None
    actividades: list[str] | None = None
    imagen_principal_url: str | None = None
    estado_destino: str | None = None
    avisos: list[AvisoDestinoCreate] | None = None


@dataclass(frozen=True)
class DestinoGestionData:
    id_destino: int
    nombre: str
    id_municipio: int
    tipos_turismo: list[str]
    estado_destino: str
    estado_coordenadas: str
    estado: str

    @classmethod
    def desde_destino(cls, destino: Destino) -> "DestinoGestionData":
        return cls(
            id_destino=destino.id_destino,
            nombre=destino.nombre,
            id_municipio=destino.id_municipio,
            tipos_turismo=list(destino.tipos_turismo),
            estado_destino=destino.estado_destino,
            estado_coordenadas=destino.estado_coordenadas,
            estado=destino.estado,
        )


@dataclass(frozen=True)
class DestinoGestionResponse:
    mensaje: str
    data: DestinoGestionData
    success: bool = True