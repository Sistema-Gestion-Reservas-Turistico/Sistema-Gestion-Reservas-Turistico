"""Errores de HU-47. La ruta inexistente reutiliza ``RutaNoEncontradaError``."""

# Comunes a los componentes del paquete (HU-47, HU-48); se reexportan aquí.
from app.domain.exceptions.paquete_turistico import (  # noqa: F401
    IdentificadorPaqueteInvalidoError,
    PaqueteNoEncontradoError,
)


class DatosVinculoInvalidosError(Exception):
    """Falta la ruta o el vehículo, o no son enteros positivos (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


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
    """Falla la base de datos o no responde Transporte (API_INT_DispoVehiculo).

    El mensaje depende del endpoint: HU-47 vincula, HU-25 asigna.
    """

    VINCULAR = "No fue posible vincular el transporte al paquete"
    ASIGNAR = "No fue posible asignar el vehículo al paquete"

    def __init__(self, mensaje: str = VINCULAR) -> None:
        super().__init__(mensaje)


class DatosAsignacionInvalidosError(Exception):
    """HU-25: falta el vehículo, el paquete o la ruta, o no son enteros positivos (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)
