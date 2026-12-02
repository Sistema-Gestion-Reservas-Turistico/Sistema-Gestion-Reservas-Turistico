"""HU-35: tipos de habitación del hotel que caben al grupo, con disponibilidad y precio."""

from collections.abc import Callable
from datetime import date, timedelta

from app.domain.exceptions.asignacion_alojamiento import (
    AlojamientoActivoNoEncontradoError,
)
from app.domain.exceptions.habitaciones_alojamiento import (
    PersistenciaHabitacionesError,
    PersonasInvalidasError,
)
from app.domain.interfaces.alojamiento import AlojamientoRepository
from app.domain.interfaces.asignacion_alojamiento import DisponibilidadHotelService
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.domain.models.habitaciones_alojamiento import (
    MENSAJE_HABITACIONES,
    MENSAJE_SIN_HABITACIONES,
    MENSAJE_SIN_HABITACIONES_PARA_GRUPO,
    HabitacionCatalogoItem,
    HabitacionesAlojamientoData,
    HabitacionesAlojamientoResponse,
)
from app.domain.models.parametros_alojamiento_alimentacion import TIPO_HABITACION
from app.domain.models.servicios_alojamiento import nombre_legible
from app.services.use_cases.consultar_avisos_destino import hoy_en_colombia
from app.services.validators.alojamiento import validar_id_alojamiento


class ConsultarHabitacionesAlojamientoUseCase:
    def __init__(
        self,
        alojamientos: AlojamientoRepository,
        valores: ValoresCategoriaRepository,
        disponibilidad: DisponibilidadHotelService,
        hoy: Callable[[], date] = hoy_en_colombia,
    ) -> None:
        self._alojamientos = alojamientos
        self._valores = valores
        self._disponibilidad = disponibilidad
        self._hoy = hoy

    def ejecutar(
        self, id_alojamiento: int | str, personas: int | str | None = None
    ) -> HabitacionesAlojamientoResponse:
        # 1. Formato (400).
        id_validado = validar_id_alojamiento(id_alojamiento)
        grupo = _validar_personas(personas)

        try:
            # 2. Alojamiento activo (404).
            alojamiento = self._alojamientos.obtener_por_id(id_validado)
            if alojamiento is None or not alojamiento.visible_en_catalogo:
                raise AlojamientoActivoNoEncontradoError()

            # 3. Tipos que caben al grupo, con su nombre en TIPO_HABITACION.
            nombres = {
                valor.codigo.casefold(): valor.nombre
                for valor in self._valores.listar(TIPO_HABITACION)
            }
            # Disponibles esta noche: la consulta no recibe fechas.
            noche = self._hoy()
            items = [
                HabitacionCatalogoItem(
                    tipo_habitacion=h.tipo_habitacion,
                    nombre=nombres.get(h.tipo_habitacion.casefold(), nombre_legible(h.tipo_habitacion)),
                    capacidad_personas=h.capacidad_personas,
                    disponibles=self._disponibilidad.habitaciones_libres(
                        alojamiento.id_alojamiento, h.tipo_habitacion, noche, noche + timedelta(days=1)
                    ),
                    precio_noche=_precio_json(h.precio_noche),
                )
                for h in alojamiento.habitaciones
                if grupo is None or h.capacidad_personas >= grupo
            ]
        except AlojamientoActivoNoEncontradoError:
            raise
        except Exception as error:
            raise PersistenciaHabitacionesError() from error

        # De la más pequeña que cabe a la más grande; a igual capacidad, la más barata.
        items.sort(key=lambda h: (h.capacidad_personas, h.precio_noche, h.tipo_habitacion))
        data = HabitacionesAlojamientoData(alojamiento.id_alojamiento, grupo, len(items), items)
        if items:
            return HabitacionesAlojamientoResponse(MENSAJE_HABITACIONES, data, True)
        mensaje = MENSAJE_SIN_HABITACIONES if grupo is None else MENSAJE_SIN_HABITACIONES_PARA_GRUPO
        return HabitacionesAlojamientoResponse(mensaje, data, False)


def _validar_personas(personas: int | str | None) -> int | None:
    if personas is None or (isinstance(personas, str) and not personas.strip()):
        return None
    if isinstance(personas, str):
        texto = personas.strip()
        personas = int(texto) if texto.isascii() and texto.isdigit() else 0
    if isinstance(personas, bool) or not isinstance(personas, int) or personas <= 0:
        raise PersonasInvalidasError()
    return personas


def _precio_json(precio: float) -> int | float:
    """260000.0 se muestra como 260000; 99500.5 conserva los decimales."""
    return int(precio) if precio == int(precio) else float(precio)
