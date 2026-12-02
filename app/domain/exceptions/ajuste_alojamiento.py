"""Errores de los ajustes del alojamiento del paquete (HU-40).

El alojamiento nuevo inexistente o inactivo (404) reutiliza
``AlojamientoActivoNoEncontradoError`` de HU-48.
"""


class DatosAjusteInvalidosError(Exception):
    """Dato faltante o inválido (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class PaqueteSinAlojamientoError(Exception):
    """El paquete no tiene un alojamiento asignado vigente (404)."""

    def __init__(self) -> None:
        super().__init__("El paquete no tiene un alojamiento asignado")


class ConflictoAjusteError(Exception):
    """Base de las reglas que responden 409."""


class SinDisponibilidadAjusteError(ConflictoAjusteError):
    def __init__(self) -> None:
        super().__init__(
            "El alojamiento nuevo no tiene habitaciones disponibles para las fechas del grupo"
        )


class AlojamientoEnVariosHotelesError(ConflictoAjusteError):
    def __init__(self) -> None:
        super().__init__(
            "El paquete tiene habitaciones en más de un alojamiento; el ajuste no puede aplicarse"
        )


class PersistenciaAjusteError(Exception):
    """Falla la base de datos o no responde Alojamiento (API_INT_DispoHotel)."""

    def __init__(self) -> None:
        super().__init__("No fue posible registrar el ajuste de alojamiento")
