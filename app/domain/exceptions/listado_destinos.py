"""Errores del listado de destinos filtrado por tipo de turismo (HU-18)."""


class TipoTurismoNoExisteError(Exception):
    """El tipo no es un valor activo de TIPO_TURISMO (400)."""

    def __init__(self) -> None:
        super().__init__(
            "El tipo de turismo indicado no existe en el catálogo de parámetros"
        )


class PersistenciaListadoDestinosError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible consultar los destinos")
