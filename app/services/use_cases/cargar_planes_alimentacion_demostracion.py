"""Planes de alimentación de demostración para NEW-07 mientras no exista HU-49.

El paquete 303 (BORRADOR) tiene plan de alimentación, así su registro de
tarifas exige ``costo_alimentacion`` como en el Caso 1 de NEW-07.
Es idempotente.
"""

from app.domain.interfaces.tarifas_paquete import PlanAlimentacionRepository


class CargarPlanesAlimentacionDemostracion:
    def __init__(self, planes: PlanAlimentacionRepository) -> None:
        self._planes = planes

    def ejecutar(self) -> None:
        self._planes.registrar_plan(303)
