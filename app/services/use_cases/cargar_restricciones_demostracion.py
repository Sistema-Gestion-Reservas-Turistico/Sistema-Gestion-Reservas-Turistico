"""Restricciones de demostración para HU-55.

Ninguna historia registra todavía las restricciones ni los rangos de edad
(pendiente definir si van en HU-01 o en una historia nueva). Los valores
son los ilustrativos de la historia:

- AVENTURA: 12 a 65 años y dos restricciones.
- ECOTURISMO, CULTURAL y GASTRONOMICO: sin restricciones registradas.

Es idempotente.
"""

from app.domain.entities.restricciones_categoria import RestriccionesCategoria
from app.domain.interfaces.restricciones_categoria import RestriccionesCategoriaRepository


class CargarRestriccionesDemostracion:
    def __init__(self, restricciones: RestriccionesCategoriaRepository) -> None:
        self._restricciones = restricciones

    def ejecutar(self) -> None:
        self._restricciones.guardar_si_no_existe(
            RestriccionesCategoria(
                categoria="AVENTURA",
                edad_minima=12,
                edad_maxima_sugerida=65,
                restricciones=(
                    "No apto para personas con problemas cardíacos",
                    "Se requiere buena condición física",
                ),
            )
        )
