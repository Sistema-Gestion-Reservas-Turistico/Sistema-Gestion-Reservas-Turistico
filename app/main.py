"""Punto de entrada: crea la app FastAPI y registra los routers."""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.dependencies.abordaje import obtener_caso_cargar_vinculos_demostracion
from app.api.dependencies.ajustes_alojamiento import obtener_caso_cargar_asignaciones_demostracion
from app.api.dependencies.alimentacion import (
    obtener_caso_actualizar_estado_menus,
    obtener_caso_cargar_alimentacion_demostracion,
)
from app.api.dependencies.alojamientos import (
    obtener_caso_cargar_alojamientos_demostracion,
    obtener_caso_cargar_parametros_servicios_alojamiento,
)
from app.api.dependencies.destinos import obtener_caso_cargar_destinos_geograficos
from app.api.dependencies.paquetes import (
    obtener_caso_cargar_restricciones_demostracion,
    obtener_caso_cargar_paquetes_demostracion,
    obtener_caso_cargar_parametros_paquetes,
    obtener_caso_cargar_tarifas_demostracion,
)
from app.api.dependencies.parametros_alojamiento_alimentacion import (
    obtener_caso_cargar_parametros_alojamiento_alimentacion,
)
from app.api.dependencies.parametros_pagos import obtener_caso_cargar_parametros_pagos
from app.api.dependencies.parametros_transporte import (
    obtener_caso_cargar_parametros_transporte,
)
from app.api.dependencies.huespedes import (
    obtener_caso_cargar_huespedes_demostracion,
    obtener_caso_cargar_tours_demostracion,
)
from app.api.dependencies.personal_operativo import obtener_caso_cargar_personal_demostracion
from app.api.dependencies.pagos import (
    obtener_caso_cargar_pagos_demostracion,
    obtener_caso_cargar_tarifas_paquete_demostracion,
)
from app.api.dependencies.reservas import obtener_caso_cargar_reservas_demostracion
from app.api.dependencies.transporte_rutas import (
    obtener_caso_cargar_rutas_transporte,
    obtener_caso_cargar_viajes_demostracion,
    obtener_caso_enviar_alertas_vencimiento,
)
from app.config import HORAS_ENTRE_ACTUALIZACION_MENUS, HORAS_ENTRE_ALERTAS_DOCUMENTOS
from app.api.dependencies.usuarios import obtener_caso_cargar_parametros_usuarios
from app.api.exception_handlers import registrar_manejadores_errores
from app.api.openapi import configurar_openapi
from app.api.routers.alimentacion_menu_api import router as alimentacion_menu_router
from app.api.routers.alimentacion_menu_especiales_api import (
    router as alimentacion_menu_especiales_router,
)
from app.api.routers.alimentacion_pedidos_api import router as alimentacion_pedidos_router
from app.api.routers.alojamiento_habitaciones_estado_api import (
    router as alojamiento_habitaciones_estado_router,
)
from app.api.routers.alojamiento_huespedes_api import router as alojamiento_huespedes_router
from app.api.routers.alojamiento_tours_api import router as alojamiento_tours_router
from app.api.routers.alojamientos_admin_api import router as alojamientos_admin_router
from app.api.routers.alojamientos_ficha_api import router as alojamientos_ficha_router
from app.api.routers.alojamientos_mapa_api import router as alojamientos_mapa_router
from app.api.routers.alojamientos_ajustes_api import router as alojamientos_ajustes_router
from app.api.routers.alojamientos_catalogo_api import router as alojamientos_catalogo_router
from app.api.routers.alojamientos_listado_api import router as alojamientos_listado_router
from app.api.routers.alojamientos_habitaciones_api import (
    router as alojamientos_habitaciones_router,
)
from app.api.routers.auth_api import router as auth_router
from app.api.routers.categorias_parametros_api import (
    router as categorias_parametros_router,
)
from app.api.routers.consulta_parametros_api import router as consulta_parametros_router
from app.api.routers.geo_autocompletar_api import router as geo_autocompletar_router
from app.api.routers.geo_destinos_admin_api import router as geo_destinos_admin_router
from app.api.routers.geo_destinos_api import router as geo_destinos_router
from app.api.routers.geo_destinos_listado_api import router as geo_destinos_listado_router
from app.api.routers.geo_destinos_mapa_api import router as geo_destinos_mapa_router
from app.api.routers.geo_destinos_cercanos_api import (
    router as geo_destinos_cercanos_router,
)
from app.api.routers.geo_destinos_avisos_api import router as geo_destinos_avisos_router
from app.api.routers.geo_estructura_territorial_api import (
    router as geo_estructura_territorial_router,
)
from app.api.routers.geo_municipios_api import router as geo_municipios_router
from app.api.routers.geo_ubicaciones_api import router as geo_ubicaciones_router
from app.api.routers.parametros_alojamiento_alimentacion_api import (
    router as alojamiento_alimentacion_router,
)
from app.api.routers.paquetes_admin_api import router as paquetes_admin_router
from app.api.routers.paquetes_alimentacion_api import router as paquetes_alimentacion_router
from app.api.routers.paquetes_alojamiento_api import router as paquetes_alojamiento_router
from app.api.routers.paquetes_catalogo_api import router as paquetes_catalogo_router
from app.api.routers.paquetes_distintivos_api import router as paquetes_distintivos_router
from app.api.routers.paquetes_restricciones_api import router as paquetes_restricciones_router
from app.api.routers.paquetes_recomendaciones_api import (
    router as paquetes_recomendaciones_router,
)
from app.api.routers.paquetes_publicacion_api import router as paquetes_publicacion_router
from app.api.routers.paquetes_tarifas_api import router as paquetes_tarifas_router
from app.api.routers.paquetes_transporte_api import router as paquetes_transporte_router
from app.api.routers.parametros_pagos_api import router as pagos_router
from app.api.routers.parametros_transporte_api import router as transporte_router
from app.api.routers.pagos_api import router as pagos_router
from app.api.routers.reservas_api import router as reservas_router
from app.api.routers.reservas_resumen_cobro_api import router as reservas_resumen_cobro_router
from app.api.routers.reservas_metodo_pago_api import router as reservas_metodo_pago_router
from app.api.routers.sistema_api import router as sistema_router
from app.api.routers.transporte_asignaciones_api import (
    router as transporte_asignaciones_router,
)
from app.api.routers.transporte_rutas_admin_api import (
    router as transporte_rutas_admin_router,
)
from app.api.routers.transporte_abordaje_api import router as transporte_abordaje_router
from app.api.routers.transporte_leyenda_api import router as transporte_leyenda_router
from app.api.routers.transporte_paradas_api import router as transporte_paradas_router
from app.api.routers.transporte_rutas_api import router as transporte_rutas_router
from app.api.routers.transporte_documentos_api import router as transporte_documentos_router
from app.api.routers.transporte_personal_api import router as transporte_personal_router
from app.api.routers.transporte_progreso_api import router as transporte_progreso_router
from app.api.routers.transporte_vehiculos_conductor_api import (
    router as transporte_vehiculos_conductor_router,
)
from app.api.routers.transporte_vehiculos_estado_api import (
    router as transporte_vehiculos_estado_router,
)
from app.api.routers.transporte_vehiculos_api import (
    router as transporte_vehiculos_router,
)
from app.api.routers.usuarios_api import router as usuarios_router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Carga los datos iniciales en los repositorios en memoria."""
    obtener_caso_cargar_parametros_transporte().ejecutar()
    obtener_caso_cargar_parametros_pagos().ejecutar()
    obtener_caso_cargar_parametros_alojamiento_alimentacion().ejecutar()
    obtener_caso_cargar_parametros_servicios_alojamiento().ejecutar()
    obtener_caso_cargar_parametros_usuarios().ejecutar()
    obtener_caso_cargar_destinos_geograficos().ejecutar()
    obtener_caso_cargar_parametros_paquetes().ejecutar()
    obtener_caso_cargar_paquetes_demostracion().ejecutar()
    obtener_caso_cargar_alimentacion_demostracion().ejecutar()
    obtener_caso_cargar_restricciones_demostracion().ejecutar()
    obtener_caso_cargar_rutas_transporte().ejecutar()
    obtener_caso_cargar_viajes_demostracion().ejecutar()
    obtener_caso_cargar_personal_demostracion().ejecutar()
    obtener_caso_cargar_vinculos_demostracion().ejecutar()
    obtener_caso_cargar_reservas_demostracion().ejecutar()
    obtener_caso_cargar_huespedes_demostracion().ejecutar()
    obtener_caso_cargar_tours_demostracion().ejecutar()
    obtener_caso_cargar_alojamientos_demostracion().ejecutar()
    obtener_caso_cargar_asignaciones_demostracion().ejecutar()
    obtener_caso_cargar_tarifas_demostracion().ejecutar()
    # Al final: necesitan los vínculos, las asignaciones y las tarifas.
    obtener_caso_cargar_tarifas_paquete_demostracion().ejecutar()
    obtener_caso_cargar_pagos_demostracion().ejecutar()
    # Tareas programadas (TEC-08).
    tareas = [
        # HU-24: alertas de vencimiento de documentos de vehículos.
        asyncio.create_task(
            _tarea_periodica(
                HORAS_ENTRE_ALERTAS_DOCUMENTOS,
                lambda: obtener_caso_enviar_alertas_vencimiento().ejecutar(),
                "alertas de documentos",
            )
        ),
        # HU-44: PROGRAMADO -> VIGENTE -> VENCIDO de los menús especiales.
        asyncio.create_task(
            _tarea_periodica(
                HORAS_ENTRE_ACTUALIZACION_MENUS,
                lambda: obtener_caso_actualizar_estado_menus().ejecutar(),
                "estados de menús especiales",
            )
        ),
    ]
    yield
    for tarea in tareas:
        tarea.cancel()
    for tarea in tareas:
        with contextlib.suppress(asyncio.CancelledError):
            await tarea


async def _tarea_periodica(horas: float, ejecutar: Callable[[], object], descripcion: str) -> None:
    """Ejecuta ``ejecutar`` cada ``horas`` horas, sin detenerse por una falla puntual."""
    while True:
        await asyncio.sleep(horas * 3600)
        try:
            ejecutar()
        except Exception:
            logging.getLogger(__name__).exception("Falló la tarea programada de %s", descripcion)


app = FastAPI(title="Sistema de Gestión de Reservas Turístico", lifespan=lifespan)

# Parámetros
app.include_router(categorias_parametros_router)
app.include_router(transporte_router)
app.include_router(pagos_router)
app.include_router(consulta_parametros_router)
app.include_router(alojamiento_alimentacion_router)
# Usuarios y sesión
app.include_router(usuarios_router)
app.include_router(auth_router)
# Geografía
app.include_router(geo_destinos_admin_router)
app.include_router(geo_destinos_listado_router)
# Antes que geo_destinos_router: si no, GET /{id_destino} atraparía "cercanos".
app.include_router(geo_destinos_cercanos_router)
app.include_router(geo_destinos_router)
app.include_router(geo_destinos_avisos_router)
app.include_router(geo_destinos_mapa_router)
app.include_router(geo_ubicaciones_router)
app.include_router(geo_autocompletar_router)
app.include_router(geo_municipios_router)
app.include_router(geo_estructura_territorial_router)
# Paquetes turísticos
app.include_router(paquetes_admin_router)
app.include_router(paquetes_catalogo_router)
app.include_router(paquetes_recomendaciones_router)
app.include_router(paquetes_distintivos_router)
app.include_router(paquetes_restricciones_router)
app.include_router(paquetes_transporte_router)
app.include_router(paquetes_alojamiento_router)
app.include_router(paquetes_alimentacion_router)
app.include_router(paquetes_tarifas_router)
app.include_router(paquetes_publicacion_router)
# Alojamientos
app.include_router(alimentacion_menu_router)
app.include_router(alimentacion_menu_especiales_router)
app.include_router(alimentacion_pedidos_router)
app.include_router(alojamientos_admin_router)
app.include_router(alojamientos_ajustes_router)
app.include_router(alojamientos_listado_router)
app.include_router(alojamientos_catalogo_router)
app.include_router(alojamientos_habitaciones_router)
app.include_router(alojamientos_ficha_router)
app.include_router(alojamientos_mapa_router)
app.include_router(alojamiento_huespedes_router)
app.include_router(alojamiento_tours_router)
app.include_router(alojamiento_habitaciones_estado_router)
# Transporte
app.include_router(transporte_vehiculos_router)
app.include_router(transporte_vehiculos_estado_router)
app.include_router(transporte_vehiculos_conductor_router)
app.include_router(transporte_documentos_router)
app.include_router(transporte_asignaciones_router)
app.include_router(transporte_rutas_admin_router)
app.include_router(transporte_rutas_router)
app.include_router(transporte_paradas_router)
app.include_router(transporte_leyenda_router)
app.include_router(transporte_progreso_router)
app.include_router(transporte_personal_router)
app.include_router(transporte_abordaje_router)
# Sistema
app.include_router(reservas_router)
app.include_router(reservas_resumen_cobro_router)
app.include_router(reservas_metodo_pago_router)
app.include_router(pagos_router)

app.include_router(sistema_router)

registrar_manejadores_errores(app)
configurar_openapi(app)
