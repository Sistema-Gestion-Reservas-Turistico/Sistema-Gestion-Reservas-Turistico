"""Errores del registro de ítems en la carta del restaurante (HU-41)."""


class DatosItemCartaInvalidosError(Exception):
    """Falta un campo obligatorio o tiene un valor inválido (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class ComponentesComboInvalidosError(DatosItemCartaInvalidosError):
    """Algún componente del combo no es un ítem del restaurante (400)."""

    def __init__(self, faltantes: list[int]) -> None:
        listado = ", ".join(str(i) for i in faltantes)
        super().__init__(f"Los componentes del combo deben ser ítems del mismo restaurante; no existen: {listado}")


class RestauranteAliadoNoEncontradoError(Exception):
    def __init__(self) -> None:
        super().__init__("No existe un restaurante aliado activo con el identificador indicado")


class ItemCartaDuplicadoError(Exception):
    def __init__(self) -> None:
        super().__init__("Ya existe un ítem con el mismo nombre y tipo en el restaurante")


class PersistenciaItemCartaError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible registrar el ítem en la carta")
