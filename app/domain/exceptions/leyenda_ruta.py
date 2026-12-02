"""Errores de la leyenda de paradas (HU-29).

El id inválido (400) y la ruta inexistente (404) reutilizan los errores de
la ruta (HU-26).
"""


class PersistenciaLeyendaError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible consultar la leyenda de la ruta")
