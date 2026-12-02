"""Errores del listado de alojamientos (HU-32)."""


class ParametroListadoInvalidoError(Exception):
    """id_municipio, pagina o tamano inválidos (400). El mensaje nombra cuál."""

    def __init__(self, parametro: str, regla: str = "un entero mayor a 0") -> None:
        super().__init__(f"El parámetro {parametro} debe ser {regla}")


class PersistenciaListadoAlojamientosError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible consultar los alojamientos")
