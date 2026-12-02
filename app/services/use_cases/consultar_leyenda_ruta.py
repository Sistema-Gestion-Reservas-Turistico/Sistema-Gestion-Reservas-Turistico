"""HU-29: un ícono por tipo de parada para pintar el mapa de la ruta."""

from app.domain.exceptions.leyenda_ruta import PersistenciaLeyendaError
from app.domain.exceptions.mapa_ruta import RutaNoEncontradaError
from app.domain.interfaces.ruta_transporte import RutaTransporteRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.domain.models.leyenda_ruta import (
    MENSAJE_LEYENDA,
    MENSAJE_SIN_PARADAS,
    LeyendaRutaData,
    LeyendaRutaResponse,
    ParadaLeyenda,
    TipoParadaLeyenda,
    icono_de_tipo_parada,
)
from app.domain.models.servicios_alojamiento import nombre_legible
from app.services.use_cases.listar_parametros_transporte import TIPO_PARADA
from app.services.validators.ruta_transporte import validar_id_ruta


class ConsultarLeyendaRutaUseCase:
    def __init__(
        self, rutas: RutaTransporteRepository, valores: ValoresCategoriaRepository
    ) -> None:
        self._rutas = rutas
        self._valores = valores

    def ejecutar(self, id_ruta: int | str) -> LeyendaRutaResponse:
        # 1. Identificador (400).
        id_validado = validar_id_ruta(id_ruta)

        try:
            # 2. Ruta existente (404).
            ruta = self._rutas.obtener_por_id(id_validado)
            if ruta is None:
                raise RutaNoEncontradaError()
            # 3. Nombre de cada tipo en TIPO_PARADA (HU-02).
            nombres = (
                {v.codigo.casefold(): v.nombre for v in self._valores.listar(TIPO_PARADA)}
                if ruta.paradas
                else {}
            )
        except RutaNoEncontradaError:
            raise
        except Exception as error:
            raise PersistenciaLeyendaError() from error

        paradas = [
            ParadaLeyenda(
                orden=parada.orden,
                nombre=parada.nombre,
                tipo_parada=parada.tipo_parada,
                icono=icono_de_tipo_parada(parada.tipo_parada),
            )
            for parada in sorted(ruta.paradas, key=lambda p: p.orden)
        ]
        # Un elemento por tipo presente, en el orden en que aparece en el recorrido.
        leyenda: list[TipoParadaLeyenda] = []
        vistos: set[str] = set()
        for parada in paradas:
            clave = parada.tipo_parada.casefold()
            if clave in vistos:
                continue
            vistos.add(clave)
            leyenda.append(
                TipoParadaLeyenda(
                    tipo_parada=parada.tipo_parada,
                    nombre=nombres.get(clave, nombre_legible(parada.tipo_parada)),
                    icono=parada.icono,
                )
            )

        data = LeyendaRutaData(id_ruta=ruta.id_ruta, leyenda=leyenda, paradas=paradas)
        if not paradas:
            return LeyendaRutaResponse(MENSAJE_SIN_PARADAS, data, False)
        return LeyendaRutaResponse(MENSAJE_LEYENDA, data, True)
