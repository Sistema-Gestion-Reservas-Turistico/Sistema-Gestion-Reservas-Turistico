"""HU-31: ubicación del alojamiento en un mapa interactivo, para que el
cliente vea qué tan cerca queda de lo que quiere visitar.

Usa las coordenadas registradas en NEW-02 y API_GoogleMaps (TEC-05) por el
mismo puerto del mapa del destino (HU-17): ambos ubican un solo punto.
"""

from app.domain.exceptions.asignacion_alojamiento import AlojamientoActivoNoEncontradoError
from app.domain.exceptions.mapa_alojamiento import (
    PersistenciaMapaAlojamientoError,
    ProveedorMapaAlojamientoNoDisponibleError,
)
from app.domain.interfaces.alojamiento import AlojamientoRepository
from app.domain.interfaces.mapa_destino import ProveedorMapaDestino
from app.domain.interfaces.territorio import TerritorioRepository
from app.domain.models.mapa_alojamiento import (
    MENSAJE_ALOJAMIENTO_SIN_COORDENADAS,
    MENSAJE_MAPA_ALOJAMIENTO,
    CoordenadasAlojamiento,
    MapaAlojamientoData,
    MapaAlojamientoResponse,
)
from app.services.validators.alojamiento import validar_id_alojamiento


class ConsultarMapaAlojamientoUseCase:
    def __init__(
        self,
        alojamientos: AlojamientoRepository,
        territorios: TerritorioRepository,
        mapas: ProveedorMapaDestino,
    ) -> None:
        self._alojamientos = alojamientos
        self._territorios = territorios
        self._mapas = mapas

    def ejecutar(self, id_alojamiento: int | str) -> MapaAlojamientoResponse:
        # 1. Identificador (400).
        id_validado = validar_id_alojamiento(id_alojamiento)

        # 2. Alojamiento activo en un municipio habilitado (404), la misma
        #    regla de la ficha (HU-33) desde la que se abre el mapa.
        try:
            alojamiento = self._alojamientos.obtener_por_id(id_validado)
            jerarquia = (
                self._territorios.obtener_jerarquia_municipio(alojamiento.id_municipio)
                if alojamiento is not None and alojamiento.visible_en_catalogo
                else None
            )
        except Exception as error:
            raise PersistenciaMapaAlojamientoError() from error
        if jerarquia is None or not jerarquia[0].habilitado:
            raise AlojamientoActivoNoEncontradoError()

        # 3. Sin coordenadas de NEW-02: 200 con success=false; no se llama al proveedor.
        if alojamiento.latitud is None or alojamiento.longitud is None:
            return MapaAlojamientoResponse(
                mensaje=MENSAJE_ALOJAMIENTO_SIN_COORDENADAS,
                data=MapaAlojamientoData(alojamiento.id_alojamiento, alojamiento.nombre, None, None),
                success=False,
            )

        # 4. API_GoogleMaps (503 si no responde).
        try:
            url_mapa = self._mapas.generar_url_mapa(alojamiento.latitud, alojamiento.longitud)
        except Exception as error:
            raise ProveedorMapaAlojamientoNoDisponibleError() from error

        return MapaAlojamientoResponse(
            mensaje=MENSAJE_MAPA_ALOJAMIENTO,
            data=MapaAlojamientoData(
                id_alojamiento=alojamiento.id_alojamiento,
                nombre=alojamiento.nombre,
                coordenadas=CoordenadasAlojamiento(alojamiento.latitud, alojamiento.longitud),
                url_mapa=url_mapa,
            ),
        )
