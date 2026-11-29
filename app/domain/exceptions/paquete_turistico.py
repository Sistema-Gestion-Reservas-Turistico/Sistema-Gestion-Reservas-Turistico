class DatosPaqueteInvalidosError(Exception):
    """Un campo del paquete falta o no cumple las reglas (HTTP 400).

    El mensaje indica el campo que falló.
    """

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class PaqueteDuplicadoError(Exception):
    def __init__(self) -> None:
        super().__init__(
            "Ya existe un paquete turístico con el mismo nombre y las mismas fechas"
        )


class PersistenciaPaqueteError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible estructurar el paquete turístico")


class IdentificadorPaqueteInvalidoError(Exception):
    def __init__(self) -> None:
        super().__init__("El identificador del paquete no es válido")


class PaqueteNoEncontradoError(Exception):
    def __init__(self) -> None:
        super().__init__("No existe un paquete con el identificador indicado")
