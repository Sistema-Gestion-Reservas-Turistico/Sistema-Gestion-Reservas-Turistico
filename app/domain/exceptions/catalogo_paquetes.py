class CategoriaCatalogoInexistenteError(Exception):
    def __init__(self) -> None:
        super().__init__("La categoría indicada no existe en el catálogo de parámetros")


class PersistenciaCatalogoPaquetesError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible consultar el catálogo de paquetes")
