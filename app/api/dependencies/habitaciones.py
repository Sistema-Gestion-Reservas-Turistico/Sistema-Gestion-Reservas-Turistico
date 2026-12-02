"""Dependencias de HU-35. Archivo aparte: usa API_INT_DispoHotel, que vive en
``paquetes.py``, y ``paquetes.py`` ya importa de ``alojamientos.py``."""

from fastapi import Depends

from app.api.dependencies.alojamientos import obtener_repositorio_alojamientos
from app.api.dependencies.paquetes import obtener_disponibilidad_hotel
from app.api.dependencies.valores_categorias_api import (
    obtener_repositorio_valores_categoria,
)
from app.domain.interfaces.alojamiento import AlojamientoRepository
from app.domain.interfaces.asignacion_alojamiento import DisponibilidadHotelService
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.services.use_cases.consultar_habitaciones_alojamiento import (
    ConsultarHabitacionesAlojamientoUseCase,
)


def obtener_caso_consultar_habitaciones(
    alojamientos: AlojamientoRepository = Depends(obtener_repositorio_alojamientos),
    valores: ValoresCategoriaRepository = Depends(obtener_repositorio_valores_categoria),
    disponibilidad: DisponibilidadHotelService = Depends(obtener_disponibilidad_hotel),
) -> ConsultarHabitacionesAlojamientoUseCase:
    return ConsultarHabitacionesAlojamientoUseCase(alojamientos, valores, disponibilidad)
