from dataclasses import dataclass
from datetime import date


TIPOS_DOCUMENTO_VEHICULO = ("SOAT", "REVISION_TECNICOMECANICA", "SEGURO")
# Sin estos vigentes el vehículo no puede operar (no se ofrece como disponible).
TIPOS_DOCUMENTO_OBLIGATORIOS = ("SOAT", "REVISION_TECNICOMECANICA")

ESTADO_DOCUMENTO_VIGENTE = "VIGENTE"
ESTADO_DOCUMENTO_POR_VENCER = "POR_VENCER"
ESTADO_DOCUMENTO_VENCIDO = "VENCIDO"


@dataclass(frozen=True)
class DocumentoVehiculo:
    """SOAT, revisión técnico-mecánica o seguro de un vehículo (HU-24)."""

    id_documento: int
    id_vehiculo: int
    tipo_documento: str
    numero_documento: str
    fecha_vencimiento: date
    fecha_expedicion: date | None = None
    archivo_url: str | None = None  # soporte almacenado (TEC-09)
    alerta_enviada: bool = False  # la tarea de alertas avisa una sola vez

    def dias_para_vencer(self, hoy: date) -> int:
        return (self.fecha_vencimiento - hoy).days

    def estado_en(self, hoy: date, dias_alerta: int) -> str:
        dias = self.dias_para_vencer(hoy)
        if dias < 0:
            return ESTADO_DOCUMENTO_VENCIDO
        if dias <= dias_alerta:
            return ESTADO_DOCUMENTO_POR_VENCER
        return ESTADO_DOCUMENTO_VIGENTE

    def vencido_en(self, hoy: date) -> bool:
        return self.dias_para_vencer(hoy) < 0
