class DatosVehiculoInvalidosError(Exception):
    """Un campo de la ficha técnica falta o no tiene el formato esperado (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class PlacaDuplicadaError(Exception):
    def __init__(self) -> None:
        super().__init__("La placa ya está registrada")


class PersistenciaVehiculoError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible registrar el vehículo")
