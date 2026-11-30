from dataclasses import dataclass

from app.domain.entities.ruta_transporte import Vehiculo


MENSAJE_ESTADO_ACTUALIZADO = "Estado del vehículo actualizado exitosamente"
MENSAJE_ESTADO_SIN_CAMBIOS = (
    "El vehículo ya se encontraba en el estado solicitado (sin cambios)"
)


@dataclass(frozen=True)
class CambiarEstadoVehiculoCreate:
    """Datos tal como llegan; el caso de uso los valida."""

    estado: str | None = None
    motivo: str | None = None


@dataclass(frozen=True)
class EstadoVehiculoData:
    id_vehiculo: int
    placa: str
    estado: str
    motivo: str | None
    fecha_actualizacion: str | None  # ISO 8601 con zona horaria de Colombia

    @classmethod
    def desde_vehiculo(cls, vehiculo: Vehiculo) -> "EstadoVehiculoData":
        fecha = vehiculo.fecha_actualizacion_estado
        return cls(
            id_vehiculo=vehiculo.id_vehiculo,
            placa=vehiculo.placa,
            estado=vehiculo.estado,
            motivo=vehiculo.motivo_estado,
            fecha_actualizacion=fecha.isoformat() if fecha is not None else None,
        )


@dataclass(frozen=True)
class EstadoVehiculoResponse:
    mensaje: str
    data: EstadoVehiculoData
    success: bool = True
