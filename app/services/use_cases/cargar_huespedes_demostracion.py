"""Huéspedes de demostración para HU-37 mientras no existan las historias que
crean huéspedes y abren o cierran el estado de cuenta (MOD-09, HU-59).

Los dos son del tour del paquete 301 que acompaña el guía de prueba
(guia.demo@correo.com):
- 7001: cuenta ABIERTA con 50.000 en cargos (Lavandería 20.000 y
  Restaurante 30.000); el siguiente cargo recibe el id 5001.
- 7002: cuenta CERRADA (409).

Es idempotente. Si el guía de prueba no existe, no crea nada.
"""

from app.domain.entities.huesped import ESTADO_CUENTA_CERRADA, CargoHuesped, Huesped
from app.domain.interfaces.huesped import HuespedRepository
from app.domain.interfaces.usuarios import UsuarioRepository
from app.services.use_cases.cargar_rutas_transporte import CORREO_GUIA_DEMO


class CargarHuespedesDemostracion:
    def __init__(self, huespedes: HuespedRepository, usuarios: UsuarioRepository) -> None:
        self._huespedes = huespedes
        self._usuarios = usuarios

    def ejecutar(self) -> None:
        guia = self._usuarios.buscar_por_correo(CORREO_GUIA_DEMO)
        if guia is None:
            return
        self._huespedes.crear_si_no_existe(
            Huesped(7001, "Laura Gómez", id_paquete=301, id_guia=guia.id),
            [
                CargoHuesped(4999, 7001, "Lavandería", 20000),
                CargoHuesped(5000, 7001, "Restaurante", 30000),
            ],
        )
        self._huespedes.crear_si_no_existe(
            Huesped(7002, "Carlos Ruiz", id_paquete=301, id_guia=guia.id, estado_cuenta=ESTADO_CUENTA_CERRADA),
            [CargoHuesped(4998, 7002, "Spa", 120000)],
        )
