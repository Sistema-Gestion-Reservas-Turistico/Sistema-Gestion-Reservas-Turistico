"""HU-17: posición del destino en un mapa interactivo."""

from app.domain.exceptions.ficha_destino import DestinoActivoNoEncontradoError
from app.domain.exceptions.mapa_destino import (
    PersistenciaMapaDestinoError,
    ProveedorMapaDestinoNoDisponibleError,
)
from app.domain.interfaces.destino import DestinoRepository
from app.domain.interfaces.mapa_destino import ProveedorMapaDestino
from app.domain.models.ficha_destino import CoordenadasDestinoItem
from app.domain.models.mapa_destino import (
    MENSAJE_MAPA_DESTINO,
    MENSAJE_SIN_COORDENADAS,
    MapaDestinoData,
    MapaDestinoResponse,
)
from app.services.validators.destino import validar_id_destino


class ConsultarMapaDestinoUseCase:
    def __init__(self, destinos: DestinoRepository, mapas: ProveedorMapaDestino) -> None:
        self._destinos = destinos
        self._mapas = mapas

    def ejecutar(self, id_destino: int | str) -> MapaDestinoResponse:
        # 1. Identificador (400).
        id_validado = validar_id_destino(id_destino)

        # 2. Destino activo (404).
        try:
            destino = self._destinos.obtener_por_id(id_validado)
        except Exception as error:
            raise PersistenciaMapaDestinoError() from error
        if destino is None or not destino.activo:
            raise DestinoActivoNoEncontradoError()

        # 3. Sin coordenadas de HU-12: 200 con success=false; no se llama al proveedor.
        if destino.latitud is None or destino.longitud is None:
            return MapaDestinoResponse(
                mensaje=MENSAJE_SIN_COORDENADAS,
                data=MapaDestinoData(destino.id_destino, destino.nombre, None, None),
                success=False,
            )

        # 4. API_GoogleMaps (503 si no responde).
        try:
            url_mapa = self._mapas.generar_url_mapa(destino.latitud, destino.longitud)
        except ProveedorMapaDestinoNoDisponibleError:
            raise
        except Exception as error:
            raise ProveedorMapaDestinoNoDisponibleError() from error

        return MapaDestinoResponse(
            mensaje=MENSAJE_MAPA_DESTINO,
            data=MapaDestinoData(
                id_destino=destino.id_destino,
                nombre=destino.nombre,
                coordenadas=CoordenadasDestinoItem(
                    latitud=destino.latitud, longitud=destino.longitud
                ),
                url_mapa=url_mapa,
            ),
            success=True,
        )
