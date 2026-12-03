"""Dependencias de HU-49: restaurantes, API_INT_ValidaMenu y el plan."""

from functools import lru_cache

from fastapi import Depends

from app.api.dependencies.paquetes import (
    obtener_repositorio_paquetes,
    obtener_repositorio_planes_alimentacion,
)
from app.api.dependencies.valores_categorias_api import (
    obtener_repositorio_valores_categoria,
)
from app.domain.interfaces.alimentacion import DisponibilidadMenuService, RestauranteRepository
from app.domain.interfaces.menu_especial import MenuEspecialRepository
from app.repositories.adapters.in_memory_menu_especial_repository import (
    InMemoryMenuEspecialRepository,
)
from app.services.use_cases.actualizar_estado_menus_especiales import (
    ActualizarEstadoMenusEspecialesUseCase,
)
from app.services.use_cases.programar_menu_especial import ProgramarMenuEspecialUseCase
from app.api.dependencies.reservas import obtener_repositorio_reservas
from app.domain.interfaces.pedido import PedidoRepository
from app.domain.interfaces.reserva import ReservaRepository
from app.repositories.adapters.in_memory_pedido_repository import InMemoryPedidoRepository
from app.services.use_cases.registrar_pedido import ConfirmarPedidoUseCase, RegistrarPedidoUseCase
from app.services.use_cases.registrar_preferencias_pedido import RegistrarPreferenciasPedidoUseCase
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.domain.interfaces.tarifas_paquete import PlanAlimentacionRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.repositories.adapters.in_memory_restaurante_repository import (
    DisponibilidadMenuInterna,
    InMemoryRestauranteRepository,
)
from app.services.use_cases.asociar_alimentacion_paquete import (
    AsociarAlimentacionPaqueteUseCase,
)
from app.services.use_cases.consultar_menu_restaurante import ConsultarMenuRestauranteUseCase
from app.services.use_cases.registrar_item_carta import RegistrarItemCartaUseCase
from app.services.use_cases.actualizar_disponibilidad_item import ActualizarDisponibilidadItemUseCase
from app.services.use_cases.cargar_planes_alimentacion_demostracion import (
    CargarPlanesAlimentacionDemostracion,
)


@lru_cache
def obtener_repositorio_restaurantes() -> InMemoryRestauranteRepository:
    return InMemoryRestauranteRepository()


def obtener_disponibilidad_menu(
    restaurantes: RestauranteRepository = Depends(obtener_repositorio_restaurantes),
) -> DisponibilidadMenuService:
    """API_INT_ValidaMenu (se reemplaza en las pruebas)."""
    return DisponibilidadMenuInterna(restaurantes)


def obtener_caso_asociar_alimentacion(
    paquetes: PaqueteTuristicoRepository = Depends(obtener_repositorio_paquetes),
    restaurantes: RestauranteRepository = Depends(obtener_repositorio_restaurantes),
    valores: ValoresCategoriaRepository = Depends(obtener_repositorio_valores_categoria),
    menu: DisponibilidadMenuService = Depends(obtener_disponibilidad_menu),
    planes: PlanAlimentacionRepository = Depends(obtener_repositorio_planes_alimentacion),
) -> AsociarAlimentacionPaqueteUseCase:
    return AsociarAlimentacionPaqueteUseCase(paquetes, restaurantes, valores, menu, planes)


def obtener_caso_cargar_alimentacion_demostracion() -> CargarPlanesAlimentacionDemostracion:
    return CargarPlanesAlimentacionDemostracion(
        obtener_repositorio_planes_alimentacion(), obtener_repositorio_restaurantes()
    )


@lru_cache
def obtener_repositorio_menus_especiales() -> InMemoryMenuEspecialRepository:
    return InMemoryMenuEspecialRepository()


def obtener_caso_consultar_menu(
    restaurantes: RestauranteRepository = Depends(obtener_repositorio_restaurantes),
    valores: ValoresCategoriaRepository = Depends(obtener_repositorio_valores_categoria),
    menus_especiales: MenuEspecialRepository = Depends(obtener_repositorio_menus_especiales),
) -> ConsultarMenuRestauranteUseCase:
    return ConsultarMenuRestauranteUseCase(restaurantes, valores, menus_especiales)


# ── HU-44: menús especiales con precios por temporada ───────────────────


def obtener_caso_programar_menu_especial(
    restaurantes: RestauranteRepository = Depends(obtener_repositorio_restaurantes),
    menus: MenuEspecialRepository = Depends(obtener_repositorio_menus_especiales),
) -> ProgramarMenuEspecialUseCase:
    return ProgramarMenuEspecialUseCase(restaurantes, menus)


def obtener_caso_actualizar_estado_menus() -> ActualizarEstadoMenusEspecialesUseCase:
    """Lo ejecuta la tarea programada del arranque (TEC-08)."""
    return ActualizarEstadoMenusEspecialesUseCase(obtener_repositorio_menus_especiales())


# ── NEW-06: pedidos de restaurante ──────────────────────────────────────


@lru_cache
def obtener_repositorio_pedidos() -> InMemoryPedidoRepository:
    return InMemoryPedidoRepository()


def obtener_caso_registrar_pedido(
    restaurantes: RestauranteRepository = Depends(obtener_repositorio_restaurantes),
    menus: MenuEspecialRepository = Depends(obtener_repositorio_menus_especiales),
    reservas: ReservaRepository = Depends(obtener_repositorio_reservas),
    pedidos: PedidoRepository = Depends(obtener_repositorio_pedidos),
) -> RegistrarPedidoUseCase:
    return RegistrarPedidoUseCase(restaurantes, menus, reservas, pedidos)


def obtener_caso_confirmar_pedido(
    pedidos: PedidoRepository = Depends(obtener_repositorio_pedidos),
    restaurantes: RestauranteRepository = Depends(obtener_repositorio_restaurantes),
) -> ConfirmarPedidoUseCase:
    return ConfirmarPedidoUseCase(pedidos, restaurantes)


def obtener_caso_registrar_preferencias(
    pedidos: PedidoRepository = Depends(obtener_repositorio_pedidos),
    restaurantes: RestauranteRepository = Depends(obtener_repositorio_restaurantes),
) -> RegistrarPreferenciasPedidoUseCase:
    """HU-42."""
    return RegistrarPreferenciasPedidoUseCase(pedidos, restaurantes)


# ── HU-41: registro de ítems en la carta ────────────────────────────────


def obtener_caso_registrar_item_carta(
    restaurantes: RestauranteRepository = Depends(obtener_repositorio_restaurantes),
    valores: ValoresCategoriaRepository = Depends(obtener_repositorio_valores_categoria),
) -> RegistrarItemCartaUseCase:
    return RegistrarItemCartaUseCase(restaurantes, valores)


# ── HU-45: pausar y reactivar ítems de la carta ─────────────────────────


def obtener_caso_actualizar_disponibilidad_item(
    restaurantes: RestauranteRepository = Depends(obtener_repositorio_restaurantes),
) -> ActualizarDisponibilidadItemUseCase:
    return ActualizarDisponibilidadItemUseCase(restaurantes)
