"""Errores de la consulta de la carta del restaurante (HU-43).

El restaurante inexistente o inactivo (404) reutiliza
``RestauranteNoEncontradoError`` de HU-49.
"""


class DatosMenuInvalidosError(Exception):
    """Falta id_restaurante o no es un entero positivo (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class EtiquetaDietaInexistenteError(Exception):
    def __init__(self) -> None:
        super().__init__("La etiqueta de dieta indicada no existe en el catálogo de parámetros")


class PersistenciaMenuError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible consultar la carta del restaurante")
