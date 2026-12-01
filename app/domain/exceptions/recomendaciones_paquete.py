"""Errores de las recomendaciones del paquete (HU-53).

El id inválido (400) reutiliza ``IdentificadorPaqueteInvalidoError``.
"""


class PaquetePublicadoNoEncontradoError(Exception):
    """El paquete no existe o aún no está PUBLICADO (404)."""

    def __init__(self) -> None:
        super().__init__("No existe un paquete publicado con el identificador indicado")


class PersistenciaRecomendacionesError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible consultar las recomendaciones del paquete")
