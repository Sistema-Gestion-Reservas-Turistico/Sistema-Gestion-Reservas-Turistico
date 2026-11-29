_NO_FUE_POSIBLE = "No fue posible consultar el mapa de la ruta"


class IdentificadorRutaInvalidoError(Exception):
    def __init__(self) -> None:
        super().__init__("El identificador de la ruta no es válido")


class RutaNoEncontradaError(Exception):
    def __init__(self) -> None:
        super().__init__("No existe una ruta con el identificador indicado")


class RutaNoAsignadaAlConductorError(Exception):
    def __init__(self) -> None:
        super().__init__(
            "La ruta no está asignada a un vehículo del conductor autenticado"
        )


class RutaSinParadasSuficientesError(Exception):
    def __init__(self) -> None:
        super().__init__(
            "La ruta no tiene al menos dos paradas con coordenadas para trazar el mapa"
        )


class PersistenciaMapaRutaError(Exception):
    """La base de datos no está disponible."""

    def __init__(self) -> None:
        super().__init__(_NO_FUE_POSIBLE)


class ProveedorMapasNoDisponibleError(Exception):
    """API_GoogleMaps (TEC-05) no respondió o devolvió un error."""

    def __init__(self) -> None:
        super().__init__(f"{_NO_FUE_POSIBLE}: el proveedor de mapas no responde")
