"""HU-33: ficha completa de un alojamiento activo para que el cliente decida
dónde hospedarse. El detalle de servicios con íconos está en HU-34 y el de
habitaciones en HU-35."""

from app.domain.exceptions.asignacion_alojamiento import AlojamientoActivoNoEncontradoError
from app.domain.exceptions.ficha_alojamiento import PersistenciaFichaAlojamientoError
from app.domain.interfaces.alojamiento import AlojamientoRepository
from app.domain.interfaces.territorio import TerritorioRepository
from app.domain.models.ficha_alojamiento import (
    MENSAJE_FICHA_ALOJAMIENTO,
    FichaAlojamientoData,
    FichaAlojamientoResponse,
)
from app.services.validators.alojamiento import validar_id_alojamiento


class ConsultarFichaAlojamientoUseCase:
    def __init__(self, alojamientos: AlojamientoRepository, territorios: TerritorioRepository) -> None:
        self._alojamientos = alojamientos
        self._territorios = territorios

    def ejecutar(self, id_alojamiento: int | str) -> FichaAlojamientoResponse:
        # 1. Identificador numérico (400).
        id_validado = validar_id_alojamiento(id_alojamiento)

        # 2. Alojamiento activo en un municipio habilitado (404), igual que el listado (HU-32).
        try:
            alojamiento = self._alojamientos.obtener_por_id(id_validado)
            jerarquia = (
                self._territorios.obtener_jerarquia_municipio(alojamiento.id_municipio)
                if alojamiento is not None and alojamiento.visible_en_catalogo
                else None
            )
        except Exception as error:
            raise PersistenciaFichaAlojamientoError() from error
        if jerarquia is None or not jerarquia[0].habilitado:
            raise AlojamientoActivoNoEncontradoError()

        municipio, departamento, _ = jerarquia
        return FichaAlojamientoResponse(
            mensaje=MENSAJE_FICHA_ALOJAMIENTO,
            data=FichaAlojamientoData(
                id_alojamiento=alojamiento.id_alojamiento,
                nombre=alojamiento.nombre,
                descripcion=alojamiento.descripcion,
                direccion=alojamiento.direccion,
                municipio=municipio.nombre,
                departamento=departamento.nombre,
                servicios=list(alojamiento.servicios),
                imagenes=list(alojamiento.imagenes),
                total_habitaciones=alojamiento.total_habitaciones,
            ),
        )
