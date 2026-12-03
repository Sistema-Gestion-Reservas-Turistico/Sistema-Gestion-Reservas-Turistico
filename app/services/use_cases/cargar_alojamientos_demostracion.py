"""Alojamientos de demostración para HU-34 (ids de los ejemplos de la historia).

- 27 "Hotel Demo del Café" (Armenia): Wi-Fi, piscina y desayuno; 40
  habitaciones SENCILLA, DOBLE, TRIPLE y FAMILIAR (HU-33 y HU-35). No se
  llama "Hotel Aliado Central" como en HU-33 porque NEW-02 registra un hotel
  con ese nombre en Armenia en su Caso 1 y chocarían (409).
  Tiene las coordenadas del ejemplo de HU-31 (4.535, -75.6757).
- 28 "Hostal Demo Sencillo" (Salento): sin servicios registrados ni
  coordenadas (Caso 2 de HU-31).
- 31 "Hostal del Café" (Armenia): destino del cambio de alojamiento (HU-40).

Los alojamientos que registre el administrador (NEW-02) siguen numerándose
desde 1 y se saltan estos ids. Es idempotente.
"""

from app.domain.entities.alojamiento import Alojamiento, HabitacionAlojamiento
from app.domain.interfaces.alojamiento import AlojamientoRepository


class CargarAlojamientosDemostracion:
    def __init__(self, alojamientos: AlojamientoRepository) -> None:
        self._alojamientos = alojamientos

    def ejecutar(self) -> None:
        self._alojamientos.crear_si_no_existe(
            Alojamiento(
                id_alojamiento=27,
                nombre="Hotel Demo del Café",
                direccion="Calle 20 # 14-35",
                id_municipio=63001,
                # HU-35: para 3 personas caben TRIPLE y FAMILIAR.
                habitaciones=(
                    HabitacionAlojamiento("SENCILLA", 8, 1, 120000.0),
                    HabitacionAlojamiento("DOBLE", 23, 2, 180000.0),
                    HabitacionAlojamiento("TRIPLE", 6, 3, 260000.0),
                    HabitacionAlojamiento("FAMILIAR", 3, 4, 320000.0),
                ),
                descripcion="Hotel en el centro de Armenia con acceso a rutas de café.",
                latitud=4.535,  # HU-31: coordenadas del ejemplo
                longitud=-75.6757,
                servicios=("WIFI", "PISCINA", "DESAYUNO"),
                imagenes=("https://cdn.example.com/hoteles/27/principal.jpg",),
            )
        )
        self._alojamientos.crear_si_no_existe(
            Alojamiento(
                id_alojamiento=28,
                nombre="Hostal Demo Sencillo",
                direccion="Calle Real # 4-10",
                id_municipio=63690,
                habitaciones=(HabitacionAlojamiento("SENCILLA", 6, 1, 90000.0),),
                descripcion="Hostal de demostración sin servicios adicionales.",
                imagenes=("https://almacenamiento.ejemplo.com/alojamientos/28/principal.jpg",),
            )
        )
        self._alojamientos.crear_si_no_existe(
            Alojamiento(
                id_alojamiento=31,
                nombre="Hostal del Café",
                direccion="Calle 18 # 13-40",
                id_municipio=63001,
                habitaciones=(
                    HabitacionAlojamiento("SENCILLA", 6, 1, 120000.0),
                    HabitacionAlojamiento("DOBLE", 10, 2, 165000.0),
                ),
                descripcion="Hostal de demostración cerca del centro de Armenia.",
                servicios=("WIFI",),
                imagenes=("https://almacenamiento.ejemplo.com/alojamientos/31/principal.jpg",),
            )
        )
