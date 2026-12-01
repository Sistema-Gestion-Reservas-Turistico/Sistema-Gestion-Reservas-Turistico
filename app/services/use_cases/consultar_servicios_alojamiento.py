"""HU-34: comodidades del hotel con su ícono."""

from app.domain.exceptions.asignacion_alojamiento import (
    AlojamientoActivoNoEncontradoError,
)
from app.domain.exceptions.servicios_alojamiento import (
    PersistenciaServiciosAlojamientoError,
)
from app.domain.interfaces.alojamiento import AlojamientoRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.domain.models.servicios_alojamiento import (
    MENSAJE_SERVICIOS,
    MENSAJE_SIN_SERVICIOS,
    SERVICIO_ALOJAMIENTO,
    ServicioAlojamientoItem,
    ServiciosAlojamientoData,
    ServiciosAlojamientoResponse,
    icono_de_servicio,
    nombre_legible,
)
from app.services.validators.alojamiento import validar_id_alojamiento


class ConsultarServiciosAlojamientoUseCase:
    def __init__(
        self, alojamientos: AlojamientoRepository, valores: ValoresCategoriaRepository
    ) -> None:
        self._alojamientos = alojamientos
        self._valores = valores

    def ejecutar(self, id_alojamiento: int | str) -> ServiciosAlojamientoResponse:
        # 1. Identificador (400).
        id_validado = validar_id_alojamiento(id_alojamiento)

        # 2. Alojamiento activo (404).
        try:
            alojamiento = self._alojamientos.obtener_por_id(id_validado)
        except Exception as error:
            raise PersistenciaServiciosAlojamientoError() from error
        if alojamiento is None or not alojamiento.visible_en_catalogo:
            raise AlojamientoActivoNoEncontradoError()

        # 3. Sin servicios: 200 con success=false.
        if not alojamiento.servicios:
            return ServiciosAlojamientoResponse(
                MENSAJE_SIN_SERVICIOS,
                ServiciosAlojamientoData(alojamiento.id_alojamiento, 0, []),
                success=False,
            )

        # 4. Nombre desde SERVICIO_ALOJAMIENTO e ícono por código.
        try:
            nombres = {
                valor.codigo.casefold(): valor.nombre
                for valor in self._valores.listar(SERVICIO_ALOJAMIENTO)
            }
        except Exception as error:
            raise PersistenciaServiciosAlojamientoError() from error

        servicios = sorted(
            (
                ServicioAlojamientoItem(
                    codigo=codigo,
                    nombre=nombres.get(codigo.casefold(), nombre_legible(codigo)),
                    icono=icono_de_servicio(codigo),
                )
                for codigo in alojamiento.servicios
            ),
            key=lambda servicio: (servicio.nombre.casefold(), servicio.codigo),
        )
        return ServiciosAlojamientoResponse(
            MENSAJE_SERVICIOS,
            ServiciosAlojamientoData(alojamiento.id_alojamiento, len(servicios), servicios),
            success=True,
        )
