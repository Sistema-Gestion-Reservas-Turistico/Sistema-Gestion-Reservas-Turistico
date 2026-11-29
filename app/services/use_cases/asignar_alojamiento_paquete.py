"""HU-48: asigna habitaciones de un alojamiento aliado a un paquete en BORRADOR."""

import re
from datetime import date

from app.domain.entities.alojamiento import ESTADO_ALOJAMIENTO_ACTIVO
from app.domain.entities.asignacion_alojamiento import (
    ESTADO_ASIGNACION_ASIGNADO,
    AsignacionAlojamiento,
)
from app.domain.entities.paquete_turistico import ESTADO_BORRADOR
from app.domain.exceptions.asignacion_alojamiento import (
    AlojamientoActivoNoEncontradoError,
    DatosAsignacionInvalidosError,
    HabitacionesNoDisponiblesError,
    PaqueteNoEditableAlojamientoError,
    PersistenciaAsignacionError,
    TipoHabitacionNoOfrecidoError,
)
from app.domain.exceptions.paquete_turistico import PaqueteNoEncontradoError
from app.domain.interfaces.alojamiento import AlojamientoRepository
from app.domain.interfaces.asignacion_alojamiento import (
    AsignacionAlojamientoRepository,
    DisponibilidadHotelService,
)
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.domain.models.asignacion_alojamiento import (
    MENSAJE_ALOJAMIENTO_ASIGNADO,
    AsignacionAlojamientoData,
    AsignacionAlojamientoResponse,
    AsignarAlojamientoCreate,
)
from app.domain.models.parametros_alojamiento_alimentacion import TIPO_HABITACION
from app.services.validators.paquete import validar_id_paquete


_FORMATO_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CAMPOS_OBLIGATORIOS = (
    "Debe indicar el alojamiento, el tipo de habitación, la cantidad de "
    "habitaciones y las fechas de ingreso y salida"
)


class AsignarAlojamientoPaqueteUseCase:
    def __init__(
        self,
        paquetes: PaqueteTuristicoRepository,
        alojamientos: AlojamientoRepository,
        asignaciones: AsignacionAlojamientoRepository,
        valores: ValoresCategoriaRepository,
        disponibilidad: DisponibilidadHotelService,
    ) -> None:
        self._paquetes = paquetes
        self._alojamientos = alojamientos
        self._asignaciones = asignaciones
        self._valores = valores
        self._disponibilidad = disponibilidad

    def ejecutar(
        self, id_paquete: int | str, datos: AsignarAlojamientoCreate
    ) -> AsignacionAlojamientoResponse:
        # 1. Formato de la solicitud (400).
        id_paquete = validar_id_paquete(id_paquete)
        id_alojamiento, tipo, cantidad, ingreso, salida = _validar_cuerpo(datos)

        # 2. Paquete en BORRADOR (404 / 409) y fechas dentro de él (400).
        paquete = self._consultar(lambda: self._paquetes.obtener_por_id(id_paquete))
        if paquete is None:
            raise PaqueteNoEncontradoError()
        if paquete.estado != ESTADO_BORRADOR:
            raise PaqueteNoEditableAlojamientoError()
        if ingreso < paquete.fecha_inicio or salida > paquete.fecha_fin:
            raise DatosAsignacionInvalidosError(
                "Las fechas de alojamiento deben estar dentro de las fechas del paquete"
            )

        # 3. Tipo de habitación activo en parámetros (400).
        activos = self._consultar(lambda: self._valores.listar_activos(TIPO_HABITACION))
        codigo = next((v.codigo for v in activos if v.codigo.casefold() == tipo.casefold()), None)
        if codigo is None:
            raise DatosAsignacionInvalidosError(
                f"El tipo de habitación {tipo} no es un valor activo de la categoría TIPO_HABITACION"
            )
        tipo = codigo  # el código tal como está registrado ("doble" -> "DOBLE")

        # 4. Alojamiento activo que ofrezca ese tipo (404 / 409).
        alojamiento = self._consultar(lambda: self._alojamientos.obtener_por_id(id_alojamiento))
        if alojamiento is None or alojamiento.estado != ESTADO_ALOJAMIENTO_ACTIVO:
            raise AlojamientoActivoNoEncontradoError()
        habitaciones_del_tipo = sum(
            h.cantidad for h in alojamiento.habitaciones if h.tipo_habitacion == tipo
        )
        if habitaciones_del_tipo == 0:
            raise TipoHabitacionNoOfrecidoError(tipo)

        # 5. API_INT_DispoHotel: ¿hay habitaciones libres? (409)
        libres = self._consultar(
            lambda: self._disponibilidad.habitaciones_libres(id_alojamiento, tipo, ingreso, salida)
        )
        if libres < cantidad:
            raise HabitacionesNoDisponiblesError()

        # 6. Registro de la asignación.
        try:
            asignacion = self._asignaciones.crear(
                AsignacionAlojamiento(
                    id_asignacion=0,
                    id_paquete=paquete.id_paquete,
                    id_alojamiento=alojamiento.id_alojamiento,
                    tipo_habitacion=tipo,
                    cantidad_habitaciones=cantidad,
                    fecha_ingreso=ingreso,
                    fecha_salida=salida,
                    estado_asignacion=ESTADO_ASIGNACION_ASIGNADO,
                ),
                habitaciones_del_tipo,
            )
        except HabitacionesNoDisponiblesError:
            raise  # otra solicitud simultánea tomó las habitaciones
        except Exception as error:
            raise PersistenciaAsignacionError() from error

        return AsignacionAlojamientoResponse(
            mensaje=MENSAJE_ALOJAMIENTO_ASIGNADO,
            data=AsignacionAlojamientoData(
                id_paquete=asignacion.id_paquete,
                id_alojamiento=asignacion.id_alojamiento,
                nombre_alojamiento=alojamiento.nombre,
                tipo_habitacion=asignacion.tipo_habitacion,
                cantidad_habitaciones=asignacion.cantidad_habitaciones,
                fecha_ingreso=asignacion.fecha_ingreso.isoformat(),
                fecha_salida=asignacion.fecha_salida.isoformat(),
                noches=asignacion.noches,
                estado_asignacion=asignacion.estado_asignacion,
            ),
        )

    @staticmethod
    def _consultar(operacion):
        """Ejecuta una lectura; si la BD o Alojamiento fallan responde 503."""
        try:
            return operacion()
        except Exception as error:
            raise PersistenciaAsignacionError() from error


def _validar_cuerpo(datos: AsignarAlojamientoCreate) -> tuple[int, str, int, date, date]:
    if (
        datos.id_alojamiento is None
        or datos.tipo_habitacion is None
        or not datos.tipo_habitacion.strip()
        or datos.cantidad_habitaciones is None
        or not (datos.fecha_ingreso or "").strip()
        or not (datos.fecha_salida or "").strip()
    ):
        raise DatosAsignacionInvalidosError(CAMPOS_OBLIGATORIOS)
    if not _entero_positivo(datos.id_alojamiento):
        raise DatosAsignacionInvalidosError(
            "El identificador del alojamiento debe ser un entero positivo"
        )
    if not _entero_positivo(datos.cantidad_habitaciones):
        raise DatosAsignacionInvalidosError(
            "La cantidad de habitaciones debe ser un entero mayor a 0"
        )
    ingreso = _convertir_fecha(datos.fecha_ingreso, "ingreso")
    salida = _convertir_fecha(datos.fecha_salida, "salida")
    if salida <= ingreso:
        raise DatosAsignacionInvalidosError(
            "La fecha de salida debe ser posterior a la fecha de ingreso"
        )
    return (
        datos.id_alojamiento,
        datos.tipo_habitacion.strip(),
        datos.cantidad_habitaciones,
        ingreso,
        salida,
    )


def _entero_positivo(valor: object) -> bool:
    return isinstance(valor, int) and not isinstance(valor, bool) and valor > 0


def _convertir_fecha(valor: str, nombre: str) -> date:
    texto = valor.strip()
    try:
        if not _FORMATO_FECHA.match(texto):
            raise ValueError(texto)
        return date.fromisoformat(texto)
    except ValueError as error:
        raise DatosAsignacionInvalidosError(
            f"La fecha de {nombre} debe tener el formato YYYY-MM-DD"
        ) from error
