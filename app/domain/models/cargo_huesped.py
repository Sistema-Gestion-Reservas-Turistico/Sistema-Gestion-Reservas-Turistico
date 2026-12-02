from dataclasses import dataclass
from typing import Any


MENSAJE_CARGO_REGISTRADO = "Cargo registrado exitosamente"


@dataclass(frozen=True)
class RegistrarCargoCreate:
    """Datos tal como llegan; el caso de uso los valida."""

    concepto: Any = None
    monto: Any = None


@dataclass(frozen=True)
class CargoHuespedData:
    id_cargo: int
    id_huesped: int
    concepto: str
    monto: int
    total_cargos: int
    moneda: str


@dataclass(frozen=True)
class CargoHuespedResponse:
    mensaje: str
    data: CargoHuespedData
    success: bool = True
