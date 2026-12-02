"""Huéspedes de demostración para HU-37 mientras no existan las historias que
crean huéspedes y abren o cierran el estado de cuenta (MOD-09, HU-59).

Los dos son del tour del paquete 301 que acompaña el guía de prueba
(guia.demo@correo.com):
- 7001: cuenta ABIERTA con 50.000 en cargos (Lavandería 20.000 y
  Restaurante 30.000); el siguiente cargo recibe el id 5001.
- 7002: cuenta CERRADA (409).

Habitaciones del hotel 27 para HU-38 (7001 viaja con un acompañante):
- 101 DOBLE, OCUPADA por 7001; 205 DOBLE, OCUPADA por 7002.
- 204 DOBLE, LIBRE y LIMPIA: destino del Caso 1.
- 206 DOBLE, LIBRE pero EN_LIMPIEZA; 207 SENCILLA, LIBRE y LIMPIA (no
  cabe el grupo de 7001).
- 2801 ("101" del hotel 28): LIBRE y LIMPIA, pero de otro alojamiento.

HU-39 cambia el estado de limpieza de estas mismas habitaciones, y HU-36
muestra la 101 y la 206 como las del tour 801 (7001 viaja con Andrés Gómez).

Es idempotente. Si el guía de prueba no existe, no crea nada.
"""

from app.domain.entities.huesped import (
    ESTADO_CUENTA_CERRADA,
    LIMPIEZA_EN_LIMPIEZA,
    OCUPACION_OCUPADA,
    CargoHuesped,
    Habitacion,
    Huesped,
)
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
        for habitacion in (
            Habitacion(101, 27, "101", "DOBLE", 2, ocupacion=OCUPACION_OCUPADA),
            Habitacion(204, 27, "204", "DOBLE", 2),
            Habitacion(205, 27, "205", "DOBLE", 2, ocupacion=OCUPACION_OCUPADA),
            Habitacion(206, 27, "206", "DOBLE", 2, limpieza=LIMPIEZA_EN_LIMPIEZA),
            Habitacion(207, 27, "207", "SENCILLA", 1),
            Habitacion(2801, 28, "101", "DOBLE", 2),
        ):
            self._huespedes.crear_habitacion_si_no_existe(habitacion)
        self._huespedes.crear_si_no_existe(
            Huesped(7001, "Laura Gómez", id_paquete=301, id_guia=guia.id, id_habitacion=101,
                    personas=2, acompanantes=("Andrés Gómez",)),
            [
                CargoHuesped(4999, 7001, "Lavandería", 20000),
                CargoHuesped(5000, 7001, "Restaurante", 30000),
            ],
        )
        self._huespedes.crear_si_no_existe(
            Huesped(7002, "Carlos Ruiz", id_paquete=301, id_guia=guia.id,
                    estado_cuenta=ESTADO_CUENTA_CERRADA, id_habitacion=205),
            [CargoHuesped(4998, 7002, "Spa", 120000)],
        )
