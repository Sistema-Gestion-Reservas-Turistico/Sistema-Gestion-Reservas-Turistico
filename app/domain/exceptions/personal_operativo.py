"""Errores de la gestión del personal operativo (NEW-04)."""


class DatosPersonalInvalidosError(Exception):
    """Documento, nombre, correo, teléfono, rol, licencia o estado inválidos (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class PersonalDuplicadoError(Exception):
    def __init__(self) -> None:
        super().__init__("Ya existe una persona con el documento o el correo indicado")


class PersonalNoEncontradoError(Exception):
    def __init__(self) -> None:
        super().__init__("No existe personal operativo con el identificador indicado")


class PersonalConAsignacionesFuturasError(Exception):
    def __init__(self, detalle: str) -> None:
        super().__init__(
            f"La persona tiene asignaciones futuras ({detalle}); reasígnelas antes de desactivarla"
        )


class PersistenciaPersonalError(Exception):
    def __init__(self, mensaje: str = "No fue posible registrar al personal operativo") -> None:
        super().__init__(mensaje)
