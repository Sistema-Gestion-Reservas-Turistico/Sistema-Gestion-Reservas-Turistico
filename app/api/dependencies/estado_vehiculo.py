from fastapi import Depends

from app.api.dependencies.paquetes import obtener_repositorio_vinculos_transporte
from app.api.dependencies.transporte_rutas import obtener_repositorio_vehiculos
from app.domain.interfaces.ruta_transporte import VehiculoRepository
from app.domain.interfaces.vinculo_transporte import VinculoTransporteRepository
from app.services.use_cases.actualizar_estado_vehiculo import (
    ActualizarEstadoVehiculoUseCase,
)


def obtener_caso_actualizar_estado_vehiculo(
    vehiculos: VehiculoRepository = Depends(obtener_repositorio_vehiculos),
    vinculos: VinculoTransporteRepository = Depends(
        obtener_repositorio_vinculos_transporte
    ),
) -> ActualizarEstadoVehiculoUseCase:
    """HU-23: los viajes programados son las asignaciones de HU-25 / HU-47."""
    return ActualizarEstadoVehiculoUseCase(vehiculos, vinculos)
