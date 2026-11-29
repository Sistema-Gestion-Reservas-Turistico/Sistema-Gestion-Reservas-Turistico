from dataclasses import dataclass

from app.domain.entities.ruta_transporte import Vehiculo


MENSAJE_VEHICULO_REGISTRADO = "Vehículo registrado exitosamente"


@dataclass(frozen=True)
class RegistrarVehiculoCreate:
    """Datos tal como llegan; el caso de uso valida cada campo."""

    placa: str | None = None
    marca: str | None = None
    modelo_anio: int | None = None
    capacidad: int | None = None
    tipo_vehiculo: str | None = None


@dataclass(frozen=True)
class VehiculoData:
    id_vehiculo: int
    placa: str
    marca: str
    modelo_anio: int
    capacidad: int
    tipo_vehiculo: str
    estado: str

    @classmethod
    def desde_vehiculo(cls, vehiculo: Vehiculo) -> "VehiculoData":
        return cls(
            id_vehiculo=vehiculo.id_vehiculo,
            placa=vehiculo.placa,
            marca=vehiculo.marca,
            modelo_anio=vehiculo.modelo_anio,
            capacidad=vehiculo.capacidad,
            tipo_vehiculo=vehiculo.tipo_vehiculo,
            estado=vehiculo.estado,
        )


@dataclass(frozen=True)
class RegistrarVehiculoResponse:
    mensaje: str
    data: VehiculoData
    success: bool = True
