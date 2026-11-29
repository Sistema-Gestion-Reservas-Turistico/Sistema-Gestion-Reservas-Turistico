"""Errores de HU-47. La ruta inexistente reutiliza ``RutaNoEncontradaError``."""


class DatosVinculoInvalidosError(Exception):
    """Falta la ruta o el vehículo, o no son enteros positivos (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class IdentificadorPaqueteInvalidoError(Exception):
    def __init__(self) -> None:
        super().__init__("El identificador del paquete no es válido")


class PaqueteNoEncontradoError(Exception):
    def __init__(self) -> None:
        super().__init__("No existe un paquete con el identificador indicado")


class VehiculoNoEncontradoError(Exception):
    def __init__(self) -> None:
        super().__init__("No existe un vehículo con el identificador indicado")


class ConflictoVinculoTransporteError(Exception):
    """Base de las reglas que responden 409; el mensaje dice cuál falló."""


class PaqueteNoEditableError(ConflictoVinculoTransporteError):
    def __init__(self) -> None:
        super().__init__(
            "El paquete ya no está en BORRADOR y no admite cambios en el transporte"
        )


class VehiculoInactivoError(ConflictoVinculoTransporteError):
    def __init__(self) -> None:
        super().__init__("El vehículo no está ACTIVO")


class CapacidadInsuficienteError(ConflictoVinculoTransporteError):
    def __init__(self, capacidad: int, cupo_maximo: int) -> None:
        super().__init__(
            f"La capacidad del vehículo ({capacidad}) es menor que el cupo "
            f"máximo del paquete ({cupo_maximo})"
        )


class VinculoDuplicadoError(ConflictoVinculoTransporteError):
    def __init__(self) -> None:
        super().__init__("El vehículo ya está vinculado a este paquete")


class VehiculoNoDisponibleError(ConflictoVinculoTransporteError):
    def __init__(self) -> None:
        super().__init__("El vehículo no está disponible para las fechas del paquete")


class PersistenciaVinculoError(Exception):
    """Falla la base de datos o no responde Transporte (API_INT_DispoVehiculo)."""

    def __init__(self) -> None:
        super().__init__("No fue posible vincular el transporte al paquete")
