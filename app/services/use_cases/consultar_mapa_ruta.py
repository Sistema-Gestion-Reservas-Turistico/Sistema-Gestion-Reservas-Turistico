from app.domain.exceptions.mapa_ruta import (
    IdentificadorRutaInvalidoError,
    PersistenciaMapaRutaError,
    ProveedorMapasNoDisponibleError,
    RutaNoAsignadaAlConductorError,
    RutaNoEncontradaError,
    RutaSinParadasSuficientesError,
)
from app.domain.interfaces.ruta_transporte import (
    ProveedorMapas,
    RutaTransporteRepository,
    VehiculoRepository,
)
from app.domain.models.mapa_ruta import (
    MENSAJE_CONSULTA_EXITOSA,
    MapaRutaData,
    MapaRutaResponse,
    PuntoMapaRuta,
)


class ConsultarMapaRutaUseCase:
    def __init__(
        self,
        rutas: RutaTransporteRepository,
        vehiculos: VehiculoRepository,
        mapas: ProveedorMapas,
    ) -> None:
        self._rutas = rutas
        self._vehiculos = vehiculos
        self._mapas = mapas

    def ejecutar(self, id_ruta: int | str, id_conductor: int) -> MapaRutaResponse:
        id_validado = self._validar_id_ruta(id_ruta)

        try:
            ruta = self._rutas.obtener_por_id(id_validado)
            vehiculo = (
                self._vehiculos.obtener_por_id(ruta.id_vehiculo)
                if ruta is not None and ruta.id_vehiculo is not None
                else None
            )
        except Exception as error:
            raise PersistenciaMapaRutaError() from error

        if ruta is None:
            raise RutaNoEncontradaError()
        if not ruta.asignada_a(vehiculo, id_conductor):
            raise RutaNoAsignadaAlConductorError()

        paradas = ruta.paradas_para_mapa()
        if len(paradas) < 2:
            raise RutaSinParadasSuficientesError()

        try:
            trazado = self._mapas.trazar_ruta(paradas)
        except ProveedorMapasNoDisponibleError:
            raise
        except Exception as error:
            raise ProveedorMapasNoDisponibleError() from error

        return MapaRutaResponse(
            mensaje=MENSAJE_CONSULTA_EXITOSA,
            data=MapaRutaData(
                id_ruta=ruta.id_ruta,
                nombre=ruta.nombre,
                distancia_km=trazado.distancia_km,
                duracion_estimada_min=trazado.duracion_estimada_min,
                puntos=[PuntoMapaRuta.desde_parada(parada) for parada in paradas],
                url_mapa=trazado.url_mapa,
            ),
        )

    @staticmethod
    def _validar_id_ruta(id_ruta: int | str) -> int:
        if isinstance(id_ruta, bool):
            raise IdentificadorRutaInvalidoError()
        if isinstance(id_ruta, str):
            texto = id_ruta.strip()
            if not texto.isascii() or not texto.isdigit():
                raise IdentificadorRutaInvalidoError()
            id_ruta = int(texto)
        if not isinstance(id_ruta, int) or id_ruta <= 0:
            raise IdentificadorRutaInvalidoError()
        return id_ruta
