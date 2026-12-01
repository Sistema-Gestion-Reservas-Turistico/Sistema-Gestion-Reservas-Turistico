class CategoriaCatalogoInexistenteError(Exception):
    def __init__(self) -> None:
        super().__init__("La categoría indicada no existe en el catálogo de parámetros")


class NivelExigenciaInexistenteError(Exception):
    """HU-52: el nivel no es un valor activo de NIVEL_EXIGENCIA (400)."""

    def __init__(self) -> None:
        super().__init__(
            "El nivel de exigencia indicado no existe en el catálogo de parámetros"
        )


class PersistenciaCatalogoPaquetesError(Exception):
    """El mensaje depende del filtro: HU-51 (catálogo) o HU-52 (exigencia física)."""

    CATALOGO = "No fue posible consultar el catálogo de paquetes"
    EXIGENCIA = "No fue posible consultar los paquetes por exigencia física"

    def __init__(self, mensaje: str = CATALOGO) -> None:
        super().__init__(mensaje)
