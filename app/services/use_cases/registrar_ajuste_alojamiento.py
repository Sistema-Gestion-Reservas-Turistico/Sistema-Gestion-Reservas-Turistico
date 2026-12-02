"""HU-40: cambio, traslado o cancelación del hospedaje de un grupo.

Actúa sobre las asignaciones vigentes del paquete (HU-48). Un cambio o
traslado las mueve al alojamiento nuevo (quedan AJUSTADAS y siguen ocupando
habitaciones); una cancelación las deja CANCELADAS y libera las habitaciones.
Cada ajuste queda registrado con motivo y fecha.
"""

from collections.abc import Callable
from dataclasses import replace
from datetime import datetime

from app.domain.entities.ajuste_alojamiento import (
    TIPO_CANCELACION,
    TIPOS_AJUSTE,
    AjusteAlojamiento,
)
from app.domain.entities.asignacion_alojamiento import (
    ESTADO_ASIGNACION_AJUSTADA,
    ESTADO_ASIGNACION_CANCELADA,
    AsignacionAlojamiento,
)
from app.domain.exceptions.ajuste_alojamiento import (
    AlojamientoEnVariosHotelesError,
    ConflictoAjusteError,
    DatosAjusteInvalidosError,
    PaqueteSinAlojamientoError,
    PersistenciaAjusteError,
    SinDisponibilidadAjusteError,
)
from app.domain.exceptions.asignacion_alojamiento import (
    AlojamientoActivoNoEncontradoError,
    HabitacionesNoDisponiblesError,
)
from app.domain.interfaces.ajuste_alojamiento import AjusteAlojamientoRepository
from app.domain.interfaces.alojamiento import AlojamientoRepository
from app.domain.interfaces.asignacion_alojamiento import (
    AsignacionAlojamientoRepository,
    DisponibilidadHotelService,
)
from app.domain.models.ajuste_alojamiento import (
    MENSAJE_AJUSTE_REGISTRADO,
    AjusteAlojamientoData,
    AjusteAlojamientoResponse,
    RegistrarAjusteCreate,
)
from app.services.use_cases.actualizar_estado_vehiculo import ahora_en_colombia


class RegistrarAjusteAlojamientoUseCase:
    def __init__(
        self,
        asignaciones: AsignacionAlojamientoRepository,
        alojamientos: AlojamientoRepository,
        disponibilidad: DisponibilidadHotelService,
        ajustes: AjusteAlojamientoRepository,
        ahora: Callable[[], datetime] = ahora_en_colombia,
    ) -> None:
        self._asignaciones = asignaciones
        self._alojamientos = alojamientos
        self._disponibilidad = disponibilidad
        self._ajustes = ajustes
        self._ahora = ahora

    def ejecutar(self, datos: RegistrarAjusteCreate) -> AjusteAlojamientoResponse:
        # 1. Formato (400).
        id_paquete = _entero_positivo(datos.id_paquete, "Debe indicar el paquete", "El identificador del paquete")
        tipo = _validar_tipo(datos.tipo_ajuste)
        es_cancelacion = tipo == TIPO_CANCELACION
        id_nuevo = None
        if not es_cancelacion:
            id_nuevo = _entero_positivo(
                datos.id_alojamiento_nuevo,
                "Para un cambio o traslado debe indicar el nuevo alojamiento",
                "El identificador del alojamiento nuevo",
            )

        try:
            # 2. Alojamiento asignado al paquete (404).
            vigentes = [a for a in self._asignaciones.listar_por_paquete(id_paquete) if a.vigente]
            if not vigentes:
                raise PaqueteSinAlojamientoError()
            hoteles = {a.id_alojamiento for a in vigentes}
            if len(hoteles) > 1:
                raise AlojamientoEnVariosHotelesError()
            id_anterior = hoteles.pop()

            # 3. Cambio o traslado: alojamiento nuevo activo (404) y con habitaciones (409).
            if not es_cancelacion:
                inventario = self._validar_alojamiento_nuevo(id_nuevo, id_anterior, vigentes)

            # 4. Motivo obligatorio, antes de guardar (400).
            motivo = _validar_motivo(datos.motivo)

            # 5. Actualizar las asignaciones y registrar la traza.
            estado = ESTADO_ASIGNACION_CANCELADA if es_cancelacion else ESTADO_ASIGNACION_AJUSTADA
            for asignacion in vigentes:
                if es_cancelacion:
                    self._asignaciones.actualizar(replace(asignacion, estado_asignacion=estado), None)
                else:
                    self._asignaciones.actualizar(
                        replace(asignacion, id_alojamiento=id_nuevo, estado_asignacion=estado),
                        inventario[asignacion.tipo_habitacion],
                    )
            ajuste = self._ajustes.registrar(
                AjusteAlojamiento(
                    id_ajuste=0,
                    id_paquete=id_paquete,
                    tipo_ajuste=tipo,
                    id_alojamiento_anterior=id_anterior,
                    id_alojamiento_nuevo=id_nuevo,
                    motivo=motivo,
                    fecha=self._ahora(),
                    estado_asignacion=estado,
                )
            )
        except HabitacionesNoDisponiblesError as error:
            raise SinDisponibilidadAjusteError() from error  # otra solicitud tomó las habitaciones
        except (
            PaqueteSinAlojamientoError,
            ConflictoAjusteError,
            AlojamientoActivoNoEncontradoError,
            DatosAjusteInvalidosError,
        ):
            raise
        except Exception as error:
            raise PersistenciaAjusteError() from error

        return AjusteAlojamientoResponse(
            mensaje=MENSAJE_AJUSTE_REGISTRADO,
            data=AjusteAlojamientoData(
                id_ajuste=ajuste.id_ajuste,
                id_paquete=ajuste.id_paquete,
                tipo_ajuste=ajuste.tipo_ajuste,
                id_alojamiento_anterior=ajuste.id_alojamiento_anterior,
                id_alojamiento_nuevo=ajuste.id_alojamiento_nuevo,
                estado_asignacion=ajuste.estado_asignacion,
            ),
        )

    def _validar_alojamiento_nuevo(
        self, id_nuevo: int, id_anterior: int, vigentes: list[AsignacionAlojamiento]
    ) -> dict[str, int]:
        """Devuelve las habitaciones por tipo del alojamiento nuevo."""
        if id_nuevo == id_anterior:
            raise DatosAjusteInvalidosError("El alojamiento nuevo debe ser distinto del actual")
        nuevo = self._alojamientos.obtener_por_id(id_nuevo)
        if nuevo is None or not nuevo.visible_en_catalogo:
            raise AlojamientoActivoNoEncontradoError()
        inventario: dict[str, int] = {}
        for habitacion in nuevo.habitaciones:
            inventario[habitacion.tipo_habitacion] = (
                inventario.get(habitacion.tipo_habitacion, 0) + habitacion.cantidad
            )
        # API_INT_DispoHotel para las fechas del grupo.
        for asignacion in vigentes:
            libres = self._disponibilidad.habitaciones_libres(
                id_nuevo, asignacion.tipo_habitacion, asignacion.fecha_ingreso, asignacion.fecha_salida
            )
            if libres < asignacion.cantidad_habitaciones:
                raise SinDisponibilidadAjusteError()
        return inventario


def _entero_positivo(valor: object, faltante: str, nombre: str) -> int:
    if valor is None:
        raise DatosAjusteInvalidosError(faltante)
    if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
        raise DatosAjusteInvalidosError(f"{nombre} debe ser un entero positivo")
    return valor


def _validar_tipo(tipo: str | None) -> str:
    codigo = tipo.strip().upper() if isinstance(tipo, str) else ""
    if codigo not in TIPOS_AJUSTE:
        raise DatosAjusteInvalidosError("El tipo de ajuste debe ser CAMBIO, TRASLADO o CANCELACION")
    return codigo


def _validar_motivo(motivo: str | None) -> str:
    texto = " ".join(motivo.split()) if isinstance(motivo, str) else ""
    if not texto:
        raise DatosAjusteInvalidosError("Debe indicar el motivo del ajuste")
    return texto
