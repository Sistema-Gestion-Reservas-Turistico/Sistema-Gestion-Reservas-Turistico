from dataclasses import dataclass


@dataclass(frozen=True)
class RestriccionesCategoria:
    """Restricciones y rango de edad sugerido de una categoría de viaje (HU-55).

    La categoría es un código de TIPO_TURISMO. Sin rango definido, las
    edades son None.
    """

    categoria: str
    edad_minima: int | None = None
    edad_maxima_sugerida: int | None = None
    restricciones: tuple[str, ...] = ()
