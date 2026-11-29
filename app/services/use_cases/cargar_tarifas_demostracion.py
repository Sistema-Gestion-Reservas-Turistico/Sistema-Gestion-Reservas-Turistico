"""Tarifas de transporte de demostración mientras no exista NEW-07.

Solo los vehículos sembrados (HU-26) tienen tarifa. Un vehículo creado con
HU-21 no tiene tarifa y, por lo tanto, un paquete que lo use no puede
publicarse (HU-50 lo rechaza con "faltan tarifas de componentes").
"""

from decimal import Decimal

from app.domain.interfaces.tarifas import TarifaTransporteRepository


_TARIFAS_DIA = {
    1: Decimal("350000"),  # TUR123, minibús de 19 puestos
    2: Decimal("280000"),  # TUR456, camioneta de 7 puestos
}


class CargarTarifasDemostracion:
    def __init__(self, tarifas: TarifaTransporteRepository) -> None:
        self._tarifas = tarifas

    def ejecutar(self) -> None:
        for id_vehiculo, valor in _TARIFAS_DIA.items():
            if self._tarifas.obtener_tarifa_dia(id_vehiculo) is None:
                self._tarifas.definir_tarifa_dia(id_vehiculo, valor)
