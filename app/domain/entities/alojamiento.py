from dataclasses import dataclass


ESTADO_ALOJAMIENTO_ACTIVO = "ACTIVO"


@dataclass(frozen=True)
class HabitacionAlojamiento:
    tipo_habitacion: str
    cantidad: int
    capacidad_personas: int
    precio_noche: float


@dataclass(frozen=True)
class Alojamiento:
    id_alojamiento: int
    nombre: str
    direccion: str
    id_municipio: int
    habitaciones: tuple[HabitacionAlojamiento, ...]
    descripcion: str = ""
    latitud: float | None = None
    longitud: float | None = None
    servicios: tuple[str, ...] = ()
    imagenes: tuple[str, ...] = ()
    estado: str = ESTADO_ALOJAMIENTO_ACTIVO

    @property
    def total_habitaciones(self) -> int:
        return sum(habitacion.cantidad for habitacion in self.habitaciones)

    @property
    def tipos_habitacion(self) -> list[str]:
        """Tipos en el orden en que se registraron, sin repetir."""
        return list(dict.fromkeys(h.tipo_habitacion for h in self.habitaciones))

    @property
    def visible_en_catalogo(self) -> bool:
        """Un alojamiento inactivo no se muestra a los clientes (HU-32)."""
        return self.estado == ESTADO_ALOJAMIENTO_ACTIVO

    def tiene_mismo_nombre_y_municipio(self, otro: "Alojamiento") -> bool:
        return (
            self.id_municipio == otro.id_municipio
            and _normalizar(self.nombre) == _normalizar(otro.nombre)
        )


def _normalizar(nombre: str) -> str:
    return " ".join(nombre.split()).casefold()
