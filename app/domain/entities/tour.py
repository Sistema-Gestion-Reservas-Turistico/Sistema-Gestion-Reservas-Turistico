"""Tour: salida de un paquete que acompaña un guía, con las habitaciones
físicas asignadas a su grupo (HU-36).

Versión mínima mientras no exista la historia que crea los tours a partir de
las reservas y la salida del paquete (pendiente de NEW-05): HU-48 reserva
habitaciones por tipo y cantidad; aquí se guardan las habitaciones concretas
(la 101, la 206...) que recibió el grupo en ese alojamiento.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Tour:
    id_tour: int
    id_paquete: int
    id_guia: int
    id_alojamiento: int
    habitaciones: tuple[int, ...] = ()  # id_habitacion de las habitaciones del grupo

    def es_del_guia(self, id_guia: int) -> bool:
        return self.id_guia == id_guia
