"""Errores de HU-19. El id inválido y el destino inexistente o inactivo
reutilizan los de la ficha (``app/domain/exceptions/ficha_destino.py``)."""


class PersistenciaAvisosDestinoError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible consultar los avisos del destino")
