from dataclasses import dataclass


MENSAJE_TARIFAS_REGISTRADAS = "Tarifas del paquete registradas exitosamente"


@dataclass(frozen=True)
class RegistrarTarifasCreate:
    """Datos tal como llegan; el caso de uso los valida."""

    costo_transporte: int | float | None = None
    costo_alojamiento: int | float | None = None
    costo_alimentacion: int | float | None = None
    moneda: str | None = None


@dataclass(frozen=True)
class TarifasPaqueteData:
    id_paquete: int
    costo_transporte: int | float
    costo_alojamiento: int | float
    costo_alimentacion: int | float
    moneda: str
    subtotal_parcial: int | float
    estado_tarifas: str


@dataclass(frozen=True)
class TarifasPaqueteResponse:
    mensaje: str
    data: TarifasPaqueteData
    success: bool = True
