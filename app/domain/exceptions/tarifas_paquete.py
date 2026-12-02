"""Errores del registro de tarifas del paquete (NEW-07).

El id inválido (400) y el paquete inexistente (404) reutilizan los errores
de los componentes del paquete.
"""


COSTO_INVALIDO = "Los costos deben ser números mayores o iguales a 0"


class DatosTarifasInvalidosError(Exception):
    """Costo faltante o inválido, moneda distinta de COP o componente no vinculado (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class PaquetePublicadoTarifasError(Exception):
    def __init__(self) -> None:
        super().__init__("El paquete ya está publicado; no se pueden modificar sus tarifas")


class PersistenciaTarifasError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible registrar las tarifas del paquete")
