"""Dependencias de HU-28: reúne reservas, transporte y el proveedor de mapas."""

from fastapi import Depends

from app.api.dependencies.destinos import obtener_proveedor_mapa_destino
from app.api.dependencies.paquetes import (
    obtener_repositorio_paquetes,
    obtener_repositorio_vinculos_transporte,
)
from app.api.dependencies.reservas import obtener_repositorio_reservas
from app.api.dependencies.transporte_rutas import obtener_repositorio_rutas
from app.domain.interfaces.mapa_destino import ProveedorMapaDestino
from app.domain.interfaces.reserva import ReservaRepository
from app.domain.interfaces.ruta_transporte import RutaTransporteRepository
from app.domain.interfaces.vinculo_transporte import VinculoTransporteRepository
from app.services.use_cases.cargar_vinculos_demostracion import CargarVinculosDemostracion
from app.services.use_cases.consultar_punto_abordaje import ConsultarPuntoAbordajeUseCase


def obtener_caso_consultar_abordaje(
    reservas: ReservaRepository = Depends(obtener_repositorio_reservas),
    vinculos: VinculoTransporteRepository = Depends(obtener_repositorio_vinculos_transporte),
    rutas: RutaTransporteRepository = Depends(obtener_repositorio_rutas),
    mapas: ProveedorMapaDestino = Depends(obtener_proveedor_mapa_destino),
) -> ConsultarPuntoAbordajeUseCase:
    """El mapa de un punto reutiliza el adaptador de API_GoogleMaps de HU-17."""
    return ConsultarPuntoAbordajeUseCase(reservas, vinculos, rutas, mapas)


def obtener_caso_cargar_vinculos_demostracion() -> CargarVinculosDemostracion:
    return CargarVinculosDemostracion(
        obtener_repositorio_paquetes(), obtener_repositorio_vinculos_transporte()
    )
