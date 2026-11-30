import re
from dataclasses import dataclass
from datetime import datetime


ESTADO_VEHICULO_ACTIVO = "ACTIVO"
ESTADO_VEHICULO_INACTIVO = "INACTIVO"
ESTADOS_OPERATIVOS_VEHICULO = (ESTADO_VEHICULO_ACTIVO, ESTADO_VEHICULO_INACTIVO)
ESTADO_RUTA_ACTIVA = "ACTIVA"
FORMATO_PLACA = re.compile(r"^[A-Z]{3}[0-9]{3}$")


def normalizar_placa(placa: str) -> str:
    """Placa sin espacios y en mayúsculas: " abc123 " -> "ABC123"."""
    return placa.strip().upper()


@dataclass(frozen=True)
class ParadaRuta:
    orden: int
    nombre: str
    latitud: float | None = None
    longitud: float | None = None
    tipo_parada: str = ""
    hora_programada: str | None = None  # "HH:MM"
    es_punto_abordaje: bool = False

    @property
    def tiene_coordenadas(self) -> bool:
        return self.latitud is not None and self.longitud is not None


@dataclass(frozen=True)
class Vehiculo:
    id_vehiculo: int
    placa: str
    id_conductor: int | None = None
    marca: str = ""
    modelo_anio: int = 0
    capacidad: int = 0
    tipo_vehiculo: str = ""
    estado: str = ESTADO_VEHICULO_ACTIVO
    # Último cambio de estado hecho por el conductor (HU-23).
    motivo_estado: str | None = None
    fecha_actualizacion_estado: datetime | None = None

    def pertenece_a(self, id_conductor: int) -> bool:
        """True si el vehículo está asignado a ese conductor (HU-22)."""
        return self.id_conductor is not None and self.id_conductor == id_conductor

    def tiene_misma_placa(self, otro: "Vehiculo") -> bool:
        return normalizar_placa(self.placa) == normalizar_placa(otro.placa)


@dataclass(frozen=True)
class RutaTransporte:
    id_ruta: int
    nombre: str
    id_vehiculo: int | None = None
    paradas: tuple[ParadaRuta, ...] = ()
    id_destino: int | None = None
    estado: str = ESTADO_RUTA_ACTIVA

    @property
    def total_paradas(self) -> int:
        return len(self.paradas)

    @property
    def puntos_abordaje(self) -> int:
        return sum(1 for parada in self.paradas if parada.es_punto_abordaje)

    def tiene_mismo_nombre_y_destino(self, otra: "RutaTransporte") -> bool:
        return (
            self.id_destino is not None
            and self.id_destino == otra.id_destino
            and _normalizar_nombre(self.nombre) == _normalizar_nombre(otra.nombre)
        )

    def paradas_para_mapa(self) -> list[ParadaRuta]:
        """Paradas con coordenadas registradas, ordenadas por su orden."""
        return sorted(
            (parada for parada in self.paradas if parada.tiene_coordenadas),
            key=lambda parada: parada.orden,
        )

    def asignada_a(self, vehiculo: Vehiculo | None, id_conductor: int) -> bool:
        """True si la ruta está asignada a un vehículo del conductor."""
        return (
            vehiculo is not None
            and self.id_vehiculo == vehiculo.id_vehiculo
            and vehiculo.id_conductor == id_conductor
        )


def _normalizar_nombre(nombre: str) -> str:
    return " ".join(nombre.split()).casefold()
