"""Errores de la programación de menús especiales (HU-44)."""


class DatosMenuEspecialInvalidosError(Exception):
    """Restaurante, nombre, fechas o ítems inválidos (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class RestauranteActivoNoEncontradoError(Exception):
    def __init__(self) -> None:
        super().__init__("No existe un restaurante aliado activo con el identificador indicado")


class VigenciaCruzadaError(Exception):
    """Un ítem ya tiene un precio especial con fechas que se cruzan (409)."""

    def __init__(self, id_item: int, id_menu_especial: int) -> None:
        super().__init__(
            f"El ítem {id_item} ya tiene un precio especial con vigencia cruzada "
            f"en el menú especial {id_menu_especial}"
        )


class PersistenciaMenuEspecialError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible programar el menú especial")
