"""Errores de la consulta del punto de abordaje (HU-28)."""

_NO_FUE_POSIBLE = "No fue posible consultar el punto de abordaje"


class IdentificadorReservaInvalidoError(Exception):
    def __init__(self) -> None:
        super().__init__("El identificador de la reserva no es válido")


class ReservaClienteNoEncontradaError(Exception):
    """La reserva no existe o es de otro cliente (404)."""

    def __init__(self) -> None:
        super().__init__("No existe una reserva del cliente con el identificador indicado")


class ReservaCanceladaAbordajeError(Exception):
    """Una reserva cancelada ya no tiene viaje que abordar (404)."""

    def __init__(self) -> None:
        super().__init__("La reserva está cancelada; no tiene punto de abordaje")


class PuntoAbordajeNoDefinidoError(Exception):
    """El paquete aún no tiene ruta vinculada o la ruta no tiene un punto de
    abordaje con coordenadas (404)."""

    def __init__(self) -> None:
        super().__init__("La reserva aún no tiene un punto de abordaje definido")


class PersistenciaAbordajeError(Exception):
    def __init__(self) -> None:
        super().__init__(_NO_FUE_POSIBLE)


class ProveedorMapaAbordajeError(Exception):
    """API_GoogleMaps (TEC-05) no respondió."""

    def __init__(self) -> None:
        super().__init__(f"{_NO_FUE_POSIBLE}: el proveedor de mapas no responde")
