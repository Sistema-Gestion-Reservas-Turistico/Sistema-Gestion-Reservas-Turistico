"""Restaurantes y plan de alimentación de demostración (HU-49).

- 12 "Restaurante Aliado Central": activo, con desayunos DISPONIBLES, una
  ensalada vegetariana y una trucha (1024 y 1031 son los ítems del menú
  especial de HU-44); el bowl vegetariano está PAUSADO (HU-43).
- 13 "Restaurante Cerrado Demo": inactivo.
- 14 "Restaurante sin Desayunos Demo": activo, desayunos AGOTADOS
  (API_INT_ValidaMenu responde que no hay menú: Caso 2 de HU-49) y sin
  platillos vegetarianos (Caso 2 de HU-43).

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
                ItemMenu("Trucha a la plancha", "ALMUERZO", id_item=1024, precio=38000, alergenos=("PESCADO",)),
                ItemMenu("Desayuno típico paisa", "DESAYUNO", id_item=1029, precio=22000, alergenos=("HUEVO", "LACTEOS")),
                ItemMenu("Calentado con arepa", "DESAYUNO", id_item=1030, precio=15000, alergenos=("HUEVO",)),
                ItemMenu("Ensalada de quinua", "ALMUERZO", id_item=1031, precio=18000, etiquetas_dieta=("VEGETARIANA",)),
                ItemMenu("Bowl de vegetales", "ALMUERZO", estado="PAUSADO", id_item=1032, precio=21000,
                         etiquetas_dieta=("VEGETARIANA",), alergenos=("SOYA",)),
            )),
            Restaurante(13, "Restaurante Cerrado Demo", menu=(ItemMenu("Desayuno", "DESAYUNO"),), estado="INACTIVO"),
            Restaurante(14, "Restaurante sin Desayunos Demo", menu=(
                ItemMenu("Desayuno continental", "DESAYUNO", estado="AGOTADO", id_item=1401, precio=19000),
                ItemMenu("Bandeja paisa", "ALMUERZO", id_item=1402, precio=32000, alergenos=("HUEVO",)),
            )),
        ):
            self._restaurantes.crear_si_no_existe(restaurante)

        if self._planes.obtener(303) is None:
            self._planes.guardar(PlanAlimentacion(303, 12, "DESAYUNO", 5))
