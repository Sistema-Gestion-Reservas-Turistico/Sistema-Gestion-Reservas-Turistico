"""HU-20: destinos activos más cercanos a una ubicación de referencia."""

import math

from app.domain.exceptions.destinos_cercanos import (
    REFERENCIA_INCOMPLETA,
    ParametroCercaniaInvalidoError,
    PersistenciaDestinosCercanosError,
)
from app.domain.interfaces.destino import DestinoRepository
from app.domain.interfaces.territorio import TerritorioRepository
from app.domain.models.destinos_cercanos import (
    LIMITE_POR_DEFECTO,
    MENSAJE_DESTINOS_CERCANOS,
    MENSAJE_SIN_DESTINOS_CERCANOS,
    RADIO_KM_POR_DEFECTO,
    DestinoCercanoItem,
    DestinosCercanosData,
    DestinosCercanosResponse,
    ReferenciaData,
)
from app.domain.value_objects.distancia import distancia_haversine_km


Parametro = str | float | int | None


class ConsultarDestinosCercanosUseCase:
    def __init__(
        self, destinos: DestinoRepository, territorios: TerritorioRepository
    ) -> None:
        self._destinos = destinos
        self._territorios = territorios

    def ejecutar(
        self,
        latitud: Parametro,
        longitud: Parametro,
        radio_km: Parametro = None,
        limite: Parametro = None,
    ) -> DestinosCercanosResponse:
        if _vacio(latitud) or _vacio(longitud):
            raise ParametroCercaniaInvalidoError(REFERENCIA_INCOMPLETA)
        lat = _numero_en_rango(latitud, -90, 90, "La latitud debe estar entre -90 y 90")
        lon = _numero_en_rango(
            longitud, -180, 180, "La longitud debe estar entre -180 y 180"
        )
        radio = _radio(radio_km)
        maximo = _limite(limite)

        try:
            candidatos = self._destinos.listar_activos_con_coordenadas()
            cercanos = sorted(
                (
                    (distancia_haversine_km(lat, lon, d.latitud, d.longitud), d)
                    for d in candidatos
                    # El repositorio ya filtra; se repite por si otro adaptador no lo hace.
                    if d.activo and d.latitud is not None and d.longitud is not None
                ),
                key=lambda par: (par[0], par[1].id_destino),
            )
            dentro = [par for par in cercanos if par[0] <= radio][:maximo]
            destinos = [
                DestinoCercanoItem(
                    id_destino=destino.id_destino,
                    nombre=destino.nombre,
                    municipio=self._nombre_municipio(destino.id_municipio),
                    distancia_km=round(distancia, 1),
                )
                for distancia, destino in dentro
            ]
        except Exception as error:
            raise PersistenciaDestinosCercanosError() from error

        data = DestinosCercanosData(
            referencia=ReferenciaData(latitud=lat, longitud=lon),
            radio_km=radio,
            total=len(destinos),
            destinos=destinos,
        )
        if not destinos:
            return DestinosCercanosResponse(MENSAJE_SIN_DESTINOS_CERCANOS, data, False)
        return DestinosCercanosResponse(MENSAJE_DESTINOS_CERCANOS, data, True)

    def _nombre_municipio(self, id_municipio: int) -> str:
        municipio = self._territorios.obtener_municipio(id_municipio)
        return municipio.nombre if municipio is not None else ""


def _vacio(valor: Parametro) -> bool:
    return valor is None or (isinstance(valor, str) and not valor.strip())


def _a_numero(valor: Parametro) -> float | None:
    """Número finito, o None si no lo es ("abc", "nan", "inf", True)."""
    if isinstance(valor, bool):
        return None
    try:
        numero = float(valor.strip() if isinstance(valor, str) else valor)
    except (TypeError, ValueError):
        return None
    return numero if math.isfinite(numero) else None


def _numero_en_rango(valor: Parametro, minimo: float, maximo: float, mensaje: str) -> float:
    numero = _a_numero(valor)
    if numero is None or not minimo <= numero <= maximo:
        raise ParametroCercaniaInvalidoError(mensaje)
    return numero


def _radio(valor: Parametro) -> float:
    if _vacio(valor):
        return RADIO_KM_POR_DEFECTO
    numero = _a_numero(valor)
    if numero is None or numero <= 0:
        raise ParametroCercaniaInvalidoError("El radio_km debe ser un número mayor a 0")
    return numero


def _limite(valor: Parametro) -> int:
    if _vacio(valor):
        return LIMITE_POR_DEFECTO
    if isinstance(valor, str):
        texto = valor.strip()
        valor = int(texto) if texto.isascii() and texto.isdigit() else None
    if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
        raise ParametroCercaniaInvalidoError("El limite debe ser un número entero mayor a 0")
    return valor
