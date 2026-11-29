"""Validaciones comunes al registro (POST) y la edición (PUT) de rutas."""

import math
import re

from app.domain.entities.ruta_transporte import (
    ESTADO_RUTA_ACTIVA,
    ParadaRuta,
    RutaTransporte,
)
from app.domain.exceptions.ficha_destino import DestinoActivoNoEncontradoError
from app.domain.exceptions.mapa_ruta import IdentificadorRutaInvalidoError
from app.domain.exceptions.ruta_transporte import (
    DatosRutaInvalidosError,
    PersistenciaRutaError,
)
from app.domain.interfaces.destino import DestinoRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.domain.models.ruta_transporte import ParadaCreate, RutaCreate
from app.services.use_cases.listar_parametros_transporte import TIPO_PARADA


MINIMO_PARADAS = 2
SIN_PARADAS_SUFICIENTES = "La ruta debe tener al menos dos paradas con coordenadas válidas"
_FORMATO_HORA = re.compile(r"^([01][0-9]|2[0-3]):[0-5][0-9]$")


class ValidadorRuta:
    def __init__(
        self,
        destinos: DestinoRepository,
        valores: ValoresCategoriaRepository,
        mensaje_persistencia: str,
    ) -> None:
        self._destinos = destinos
        self._valores = valores
        self._mensaje_persistencia = mensaje_persistencia

    def construir(
        self,
        datos: RutaCreate,
        id_ruta: int = 0,
        id_vehiculo: int | None = None,
        estado: str = ESTADO_RUTA_ACTIVA,
    ) -> RutaTransporte:
        """Valida los datos y devuelve la ruta lista para guardar.

        Primero el formato (400), luego el destino (404) y por último los
        tipos de parada contra parámetros (400).
        """
        if datos.nombre is None or not datos.nombre.strip():
            raise DatosRutaInvalidosError("El nombre de la ruta es obligatorio")
        id_destino = _validar_id_destino(datos.id_destino)
        paradas = _validar_paradas(datos.paradas)

        self._validar_destino_activo(id_destino)
        paradas = self._normalizar_tipos(paradas)

        return RutaTransporte(
            id_ruta=id_ruta,
            nombre=" ".join(datos.nombre.split()),
            id_destino=id_destino,
            id_vehiculo=id_vehiculo,
            paradas=paradas,
            estado=estado,
        )

    def _validar_destino_activo(self, id_destino: int) -> None:
        try:
            destino = self._destinos.obtener_por_id(id_destino)
        except Exception as error:
            raise PersistenciaRutaError(self._mensaje_persistencia) from error
        if destino is None or not destino.activo:
            raise DestinoActivoNoEncontradoError()

    def _normalizar_tipos(self, paradas: tuple[ParadaRuta, ...]) -> tuple[ParadaRuta, ...]:
        """Cambia cada tipo por el código registrado en TIPO_PARADA."""
        try:
            activos = {
                valor.codigo.casefold(): valor.codigo
                for valor in self._valores.listar_activos(TIPO_PARADA)
            }
        except Exception as error:
            raise PersistenciaRutaError(self._mensaje_persistencia) from error

        normalizadas = []
        for parada in paradas:
            codigo = activos.get(parada.tipo_parada.casefold())
            if codigo is None:
                raise DatosRutaInvalidosError(
                    f"El tipo de parada {parada.tipo_parada} no es un valor activo "
                    "de la categoría TIPO_PARADA"
                )
            normalizadas.append(
                ParadaRuta(
                    orden=parada.orden,
                    nombre=parada.nombre,
                    latitud=parada.latitud,
                    longitud=parada.longitud,
                    tipo_parada=codigo,
                    hora_programada=parada.hora_programada,
                    es_punto_abordaje=parada.es_punto_abordaje,
                )
            )
        return tuple(normalizadas)


def validar_id_ruta(id_ruta: int | str) -> int:
    """Identificador de ruta de la URL: entero positivo ("abc" -> 400)."""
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


# ── Validaciones de formato ──────────────────────────────────────────────


def _entero_positivo(valor: object) -> bool:
    return isinstance(valor, int) and not isinstance(valor, bool) and valor > 0


def _numero(valor: object) -> bool:
    return (
        isinstance(valor, (int, float))
        and not isinstance(valor, bool)
        and math.isfinite(valor)
    )


def _validar_id_destino(id_destino: int | None) -> int:
    if id_destino is None:
        raise DatosRutaInvalidosError("El identificador del destino es obligatorio")
    if not _entero_positivo(id_destino):
        raise DatosRutaInvalidosError(
            "El identificador del destino debe ser un entero positivo"
        )
    return id_destino


def _validar_paradas(paradas: list[ParadaCreate] | None) -> tuple[ParadaRuta, ...]:
    if not paradas or len(paradas) < MINIMO_PARADAS:
        raise DatosRutaInvalidosError(SIN_PARADAS_SUFICIENTES)

    validadas = tuple(_validar_parada(parada) for parada in paradas)

    ordenes = sorted(parada.orden for parada in validadas)
    if ordenes != list(range(1, len(validadas) + 1)):
        raise DatosRutaInvalidosError(
            "El orden de las paradas debe ser consecutivo empezando en 1"
        )
    if not any(parada.es_punto_abordaje for parada in validadas):
        raise DatosRutaInvalidosError("Al menos una parada debe ser punto de abordaje")

    return tuple(sorted(validadas, key=lambda parada: parada.orden))


def _validar_parada(parada: ParadaCreate) -> ParadaRuta:
    if not _entero_positivo(parada.orden):
        raise DatosRutaInvalidosError(
            "El orden de las paradas debe ser consecutivo empezando en 1"
        )
    if parada.nombre is None or not parada.nombre.strip():
        raise DatosRutaInvalidosError("Cada parada debe tener un nombre")
    if parada.tipo_parada is None or not parada.tipo_parada.strip():
        raise DatosRutaInvalidosError("Cada parada debe indicar el tipo de parada")
    if parada.latitud is None or parada.longitud is None:
        raise DatosRutaInvalidosError("Cada parada debe tener latitud y longitud")
    if not _numero(parada.latitud) or not -90 <= parada.latitud <= 90:
        raise DatosRutaInvalidosError(
            "La latitud de cada parada debe estar entre -90 y 90"
        )
    if not _numero(parada.longitud) or not -180 <= parada.longitud <= 180:
        raise DatosRutaInvalidosError(
            "La longitud de cada parada debe estar entre -180 y 180"
        )
    hora = parada.hora_programada.strip() if parada.hora_programada else None
    if hora is not None and not _FORMATO_HORA.fullmatch(hora):
        raise DatosRutaInvalidosError(
            "La hora programada debe tener el formato HH:MM (24 horas)"
        )
    return ParadaRuta(
        orden=parada.orden,
        nombre=parada.nombre.strip(),
        latitud=float(parada.latitud),
        longitud=float(parada.longitud),
        tipo_parada=parada.tipo_parada.strip(),
        hora_programada=hora,
        es_punto_abordaje=bool(parada.es_punto_abordaje),
    )
