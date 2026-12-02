"""Huésped de un tour y los cargos de su estado de cuenta (HU-37).

Versión mínima mientras no existan las historias que crean huéspedes y que
abren o cierran el estado de cuenta (MOD-09, HU-59): cada huésped es de un
paquete, lo acompaña un guía y tiene su estado de cuenta ABIERTA o CERRADA.
"""

from dataclasses import dataclass


ESTADO_CUENTA_ABIERTA = "ABIERTA"
ESTADO_CUENTA_CERRADA = "CERRADA"
MONEDA_CARGOS = "COP"


@dataclass(frozen=True)
class Huesped:
    id_huesped: int
    nombre: str
    id_paquete: int
    id_guia: int
    estado_cuenta: str = ESTADO_CUENTA_ABIERTA

    @property
    def cuenta_abierta(self) -> bool:
        return self.estado_cuenta == ESTADO_CUENTA_ABIERTA

    def es_del_guia(self, id_guia: int) -> bool:
        return self.id_guia == id_guia


@dataclass(frozen=True)
class CargoHuesped:
    id_cargo: int
    id_huesped: int
    concepto: str
    monto: int  # pesos colombianos, sin decimales
    moneda: str = MONEDA_CARGOS
