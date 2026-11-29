from dataclasses import dataclass


@dataclass(frozen=True)
class ParadaRuta:
    orden: int
    nombre: str
    latitud: float | None = None
    longitud: float | None = None

    @property
    def tiene_coordenadas(self) -> bool:
        return self.latitud is not None and self.longitud is not None


@dataclass(frozen=True)
class Vehiculo:
    id_vehiculo: int
    placa: str
    id_conductor: int | None = None


@dataclass(frozen=True)
class RutaTransporte:
    id_ruta: int
    nombre: str
    id_vehiculo: int | None = None
    paradas: tuple[ParadaRuta, ...] = ()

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
