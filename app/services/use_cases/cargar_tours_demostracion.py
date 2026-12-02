"""Tours de demostración para HU-36, mientras no exista la historia que crea
los tours desde las reservas y la salida del paquete (pendiente de NEW-05).

Ambos los acompaña el guía de prueba (guia.demo@correo.com):
- 801: paquete 301 en el hotel 27, con las habitaciones 101 (OCUPADA por
  7001 "Laura Gómez" y su acompañante) y 206 (LIBRE, EN_LIMPIEZA).
- 802: paquete 302 en el hotel 27, aún sin habitaciones asignadas (200 con
  lista vacía y success false).

Las habitaciones las crea ``CargarHuespedesDemostracion``. Es idempotente; si
el guía de prueba no existe, no crea nada.
"""

from app.domain.entities.tour import Tour
from app.domain.interfaces.tour import TourRepository
from app.domain.interfaces.usuarios import UsuarioRepository
from app.services.use_cases.cargar_rutas_transporte import CORREO_GUIA_DEMO


class CargarToursDemostracion:
    def __init__(self, tours: TourRepository, usuarios: UsuarioRepository) -> None:
        self._tours = tours
        self._usuarios = usuarios

    def ejecutar(self) -> None:
        guia = self._usuarios.buscar_por_correo(CORREO_GUIA_DEMO)
        if guia is None:
            return
        self._tours.crear_si_no_existe(Tour(801, 301, guia.id, 27, habitaciones=(101, 206)))
        self._tours.crear_si_no_existe(Tour(802, 302, guia.id, 27))
