"""Errores de la asociación del plan de alimentación al paquete (HU-49).

El id inválido (400) y el paquete inexistente (404) reutilizan los errores
de los componentes del paquete.
"""


class DatosAlimentacionInvalidosError(Exception):
    """Restaurante, tipo o días faltantes o inválidos (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class RestauranteNoEncontradoError(Exception):
    def __init__(self) -> None:
        super().__init__("No existe un restaurante activo con el identificador indicado")


class ConflictoAlimentacionError(Exception):
    """Base de las reglas que responden 409."""


class PaqueteNoEditableAlimentacionError(ConflictoAlimentacionError):
    def __init__(self) -> None:
        super().__init__(
            "El paquete ya no está en BORRADOR y no admite cambios en la alimentación"
        )


class MenuNoDisponibleError(ConflictoAlimentacionError):
    def __init__(self) -> None:
        super().__init__(
            "El restaurante no tiene menú disponible para el tipo de alimentación solicitado"
        )


class PersistenciaAlimentacionError(Exception):
    """Falla la base de datos o no responde Alimentación (API_INT_ValidaMenu)."""

    def __init__(self) -> None:
        super().__init__("No fue posible incluir el plan de alimentación en el paquete")
