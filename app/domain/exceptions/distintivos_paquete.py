"""Errores de los distintivos del paquete (HU-54).

El id inválido (400) reutiliza ``IdentificadorPaqueteInvalidoError`` y el
paquete inexistente o no publicado (404), ``PaquetePublicadoNoEncontradoError``.
"""


class PersistenciaDistintivosError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible consultar los distintivos del paquete")
