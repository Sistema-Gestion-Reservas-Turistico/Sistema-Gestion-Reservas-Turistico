"""Errores de HU-48. El paquete inexistente y el id inválido son los comunes
de ``app/domain/exceptions/paquete_turistico.py``."""


class DatosAsignacionInvalidosError(Exception):
    """Un campo falta, tiene mal formato o incumple una regla de fechas (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class AlojamientoActivoNoEncontradoError(Exception):
    def __init__(self) -> None:
        super().__init__("No existe un alojamiento activo con el identificador indicado")


class ConflictoAsignacionAlojamientoError(Exception):
    """Base de las reglas que responden 409; el mensaje dice cuál falló."""


class PaqueteNoEditableAlojamientoError(ConflictoAsignacionAlojamientoError):
    def __init__(self) -> None:
        super().__init__(
            "El paquete ya no está en BORRADOR y no admite cambios en el alojamiento"
        )


class TipoHabitacionNoOfrecidoError(ConflictoAsignacionAlojamientoError):
    def __init__(self, tipo_habitacion: str) -> None:
        super().__init__(
            f"El alojamiento no ofrece habitaciones del tipo {tipo_habitacion}"
        )


class HabitacionesNoDisponiblesError(ConflictoAsignacionAlojamientoError):
    def __init__(self) -> None:
        super().__init__(
            "El alojamiento no tiene habitaciones disponibles del tipo y "
            "cantidad solicitados para las fechas indicadas"
        )


class PersistenciaAsignacionError(Exception):
    """Falla la base de datos o no responde Alojamiento (API_INT_DispoHotel)."""

    def __init__(self) -> None:
        super().__init__("No fue posible asignar el alojamiento al paquete")
