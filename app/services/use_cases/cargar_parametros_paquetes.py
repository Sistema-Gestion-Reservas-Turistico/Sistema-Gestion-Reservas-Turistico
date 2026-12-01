from app.domain.models.paquete_turistico import NIVEL_EXIGENCIA, TIPO_TURISMO
from app.services.use_cases.sembrar_parametros import SembradorParametros


# (clave, nombre, descripción, [(código, nombre), ...])
_PARAMETROS_INICIALES = (
    (
        TIPO_TURISMO,
        "Tipo de turismo",
        "Categorías de turismo de los paquetes",
        (
            ("AVENTURA", "Aventura"),
            ("ECOTURISMO", "Ecoturismo"),
            ("CULTURAL", "Cultural"),
            ("GASTRONOMICO", "Gastronómico"),
        ),
    ),
    (
        NIVEL_EXIGENCIA,
        "Nivel de exigencia",
        "Nivel de exigencia física del paquete",
        (
            ("BAJO", "Bajo"),
            ("MEDIO", "Medio"),
            ("ALTO", "Alto"),
        ),
    ),
)


class CargarParametrosPaquetes(SembradorParametros):
    """Siembra las categorías de parámetros que usan los paquetes (HU-46)."""

    DEFINICIONES = _PARAMETROS_INICIALES
