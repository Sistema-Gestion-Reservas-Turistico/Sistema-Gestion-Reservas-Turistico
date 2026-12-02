"""Viajes programados de demostración para HU-30 mientras no exista la
historia que programa los viajes.

- Ruta 44 (Armenia - Salento) el 2027-02-05, de 07:00 a 09:30. Sus paradas
  son a las 07:00, 07:45 y 08:30: a las 08:15 el avance es 50,0 % con 2 de 3
  paradas completadas (Caso 1).
- El 2027-03-01 no tiene viaje (Caso 2).

Es idempotente.
"""

from datetime import date, time

from app.domain.entities.viaje_programado import ViajeProgramado
from app.domain.interfaces.viaje_programado import ViajeProgramadoRepository


class CargarViajesDemostracion:
    def __init__(self, viajes: ViajeProgramadoRepository) -> None:
        self._viajes = viajes

    def ejecutar(self) -> None:
        self._viajes.crear_si_no_existe(ViajeProgramado(44, date(2027, 2, 5), time(7, 0), time(9, 30)))
