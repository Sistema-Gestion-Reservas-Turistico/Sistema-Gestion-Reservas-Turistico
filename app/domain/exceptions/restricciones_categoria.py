"""Errores de las restricciones de una categoría de viaje (HU-55).

La categoría inexistente (404) reutiliza ``CategoriaCatalogoInexistenteError``
del catálogo de paquetes (HU-51).
"""


class FormatoCategoriaInvalidoError(Exception):
    def __init__(self) -> None:
        super().__init__("La categoría solo admite letras mayúsculas, números y guion bajo")


class PersistenciaRestriccionesError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible consultar las restricciones de la categoría")
