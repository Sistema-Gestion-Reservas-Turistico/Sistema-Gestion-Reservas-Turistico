"""Restaurantes y plan de alimentación de demostración (HU-49).

- 12 "Restaurante Aliado Central": activo, con desayunos DISPONIBLES.
- 13 "Restaurante Cerrado Demo": inactivo.
- 14 "Restaurante sin Desayunos Demo": activo, desayunos AGOTADOS
  (API_INT_ValidaMenu responde que no hay menú: Caso 2 de HU-49).

El paquete 303 (BORRADOR, 5 días) trae un plan de desayuno con el 12, así
NEW-07 exige ``costo_alimentacion`` en su Caso 1. Es idempotente.
"""

from app.domain.entities.alimentacion import ItemMenu, PlanAlimentacion, Restaurante
from app.domain.interfaces.alimentacion import RestauranteRepository
from app.domain.interfaces.tarifas_paquete import PlanAlimentacionRepository


class CargarPlanesAlimentacionDemostracion:
    def __init__(
        self, planes: PlanAlimentacionRepository, restaurantes: RestauranteRepository
    ) -> None:
        self._planes = planes
        self._restaurantes = restaurantes

    def ejecutar(self) -> None:
        for restaurante in (
            Restaurante(12, "Restaurante Aliado Central", menu=(
                ItemMenu("Desayuno típico paisa", "DESAYUNO"),
                ItemMenu("Calentado con arepa", "DESAYUNO"),
            )),
            Restaurante(13, "Restaurante Cerrado Demo", menu=(ItemMenu("Desayuno", "DESAYUNO"),), estado="INACTIVO"),
            Restaurante(14, "Restaurante sin Desayunos Demo", menu=(
                ItemMenu("Desayuno continental", "DESAYUNO", estado="AGOTADO"),
            )),
        ):
            self._restaurantes.crear_si_no_existe(restaurante)

        if self._planes.obtener(303) is None:
            self._planes.guardar(PlanAlimentacion(303, 12, "DESAYUNO", 5))
