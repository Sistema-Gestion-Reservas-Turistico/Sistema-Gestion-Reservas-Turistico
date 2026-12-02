from dataclasses import dataclass


MENSAJE_RESUMEN_COBRO = "Consulta del resumen de cobro exitosa"
MENSAJE_RESERVA_NO_ENCONTRADA = "No existe una reserva del cliente con el identificador indicado"


@dataclass(frozen=True)
class DesgloseCobro:
    costo_transporte: int
    costo_alojamiento: int
    costo_alimentacion: int


@dataclass(frozen=True)
class ResumenCobroData:
    id_reserva: int
    id_paquete: int
    nombre_paquete: str
    estado_reserva: str
    desglose: DesgloseCobro
    subtotal: int
    impuestos: int
    total: int
    moneda: str


@dataclass(frozen=True)
class ResumenCobroResponse:
    mensaje: str
    data: ResumenCobroData
    success: bool = True
