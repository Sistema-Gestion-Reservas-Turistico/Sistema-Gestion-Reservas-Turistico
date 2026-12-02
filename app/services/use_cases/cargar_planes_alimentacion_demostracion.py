"""Restaurantes y plan de alimentación de demostración (HU-49).

- 12 "Restaurante Aliado Central": activo, con desayunos DISPONIBLES, una
  ensalada vegetariana (1031) y una bandeja paisa de 32.000 (1024): son los
  ítems del menú especial de HU-44 y del pedido de NEW-06. El bowl
  vegetariano (1032) está PAUSADO (HU-43 y Caso 2 de NEW-06). Para HU-42
  la bandeja trae "Chicharrón" entre sus ingredientes y la carta permite
  agregar "Aguacate", "Queso", "Huevo frito" y "Maduro extra". Los ítems
  ocupan las posiciones 1 a 5 de la carta; HU-41 registra los nuevos al final
  o en la posición indicada (el siguiente id es 1403). Como la bandeja paisa
  ya existe, registrarla otra vez como PLATILLO responde 409.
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
                ItemMenu("Bandeja paisa", "ALMUERZO", id_item=1024, precio=32000, alergenos=("HUEVO",), orden=1,
                         ingredientes=("Frijoles", "Arroz", "Carne molida", "Chicharrón", "Chorizo", "Huevo",
                                       "Plátano maduro", "Arepa")),
                ItemMenu("Desayuno típico paisa", "DESAYUNO", id_item=1029, precio=22000, alergenos=("HUEVO", "LACTEOS"), orden=2,
                         ingredientes=("Huevos pericos", "Arepa", "Queso", "Chocolate")),
                ItemMenu("Calentado con arepa", "DESAYUNO", id_item=1030, precio=15000, alergenos=("HUEVO",), orden=3,
                         ingredientes=("Frijoles", "Arroz", "Huevo", "Arepa")),
                ItemMenu("Ensalada de quinua", "ALMUERZO", id_item=1031, precio=18000, etiquetas_dieta=("VEGETARIANA",), orden=4,
                         ingredientes=("Quinua", "Tomate", "Pepino", "Aguacate", "Maní")),
                ItemMenu("Bowl de vegetales", "ALMUERZO", estado="PAUSADO", id_item=1032, precio=21000,
                         etiquetas_dieta=("VEGETARIANA",), alergenos=("SOYA",), orden=5),
            ), adicionales=("Aguacate", "Queso", "Huevo frito", "Maduro extra")),
            Restaurante(13, "Restaurante Cerrado Demo", menu=(ItemMenu("Desayuno", "DESAYUNO"),), estado="INACTIVO"),
            Restaurante(14, "Restaurante sin Desayunos Demo", menu=(
                ItemMenu("Desayuno continental", "DESAYUNO", estado="AGOTADO", id_item=1401, precio=19000, orden=1),
                ItemMenu("Bandeja paisa", "ALMUERZO", id_item=1402, precio=32000, alergenos=("HUEVO",), orden=2),
            )),
        ):
            self._restaurantes.crear_si_no_existe(restaurante)

        if self._planes.obtener(303) is None:
            self._planes.guardar(PlanAlimentacion(303, 12, "DESAYUNO", 5))
