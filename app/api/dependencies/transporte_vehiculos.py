from fastapi import Depends

from app.api.dependencies.transporte_rutas import obtener_repositorio_vehiculos
from app.api.dependencies.valores_categorias_api import (
    obtener_repositorio_valores_categoria,
)
from app.domain.interfaces.ruta_transporte import VehiculoRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.services.use_cases.registrar_vehiculo import RegistrarVehiculoUseCase


def obtener_caso_registrar_vehiculo(
    vehiculos: VehiculoRepository = Depends(obtener_repositorio_vehiculos),
    valores: ValoresCategoriaRepository = Depends(obtener_repositorio_valores_categoria),
) -> RegistrarVehiculoUseCase:
    return RegistrarVehiculoUseCase(vehiculos, valores)
