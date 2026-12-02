"""Errores de la consulta de paradas de la ruta (HU-27).

El id inválido (400) y la ruta inexistente (404) reutilizan los errores de
la ruta (HU-26).
"""


class PersistenciaParadasError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible consultar las paradas de la ruta")
