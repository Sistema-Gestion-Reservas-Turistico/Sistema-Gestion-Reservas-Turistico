"""Validaciones comunes al registro (POST) y la edición (PUT) de destinos."""

from dataclasses import replace
from datetime import date
from urllib.parse import urlparse

from app.domain.entities.destino import (
    COORDENADAS_PENDIENTES,
    ESTADO_DESTINO_ABIERTO,
    ESTADOS_DESTINO,
    ActividadDestino,
    AvisoDestino,
    Destino,
)
from app.domain.exceptions.alojamiento import MunicipioHabilitadoNoEncontradoError
from app.domain.exceptions.gestion_destino import (
    SIN_TIPOS_TURISMO,
    DatosDestinoInvalidosError,
    PersistenciaDestinoError,
)
from app.domain.interfaces.territorio import TerritorioRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.domain.models.destino import AvisoDestinoCreate, DestinoCreate
from app.domain.models.paquete_turistico import TIPO_TURISMO


class ValidadorDestino:
    def __init__(
        self,
        territorios: TerritorioRepository,
        valores: ValoresCategoriaRepository,
        mensaje_persistencia: str,
    ) -> None:
        self._territorios = territorios
        self._valores = valores
        self._mensaje_persistencia = mensaje_persistencia

    def construir(self, datos: DestinoCreate, actual: Destino | None = None) -> Destino:
        """Valida los datos y devuelve la entidad lista para guardar.

        Primero el formato (400), luego el municipio (404) y por último los
        tipos de turismo contra parámetros (400).

        Al editar (``actual``) se conservan el id, el estado del registro y
        las coordenadas de HU-12, salvo que cambie el municipio: entonces las
        coordenadas ya no le corresponden y vuelven a PENDIENTES.
        """
        nombre = _texto_obligatorio(datos.nombre, "El nombre del destino es obligatorio")
        id_municipio = _validar_id_municipio(datos.id_municipio)
        tipos = _validar_tipos_turismo(datos.tipos_turismo)
        actividades = _validar_actividades(datos.actividades)
        imagen = _validar_imagen(datos.imagen_principal_url)
        estado_destino = _validar_estado_destino(datos.estado_destino)
        avisos = _validar_avisos(datos.avisos)

        self._validar_municipio_habilitado(id_municipio)
        tipos = self._normalizar_tipos(tipos)

        destino = Destino(
            id_destino=0,
            nombre=nombre,
            id_municipio=id_municipio,
            descripcion=(datos.descripcion or "").strip(),
            tipos_turismo=tipos,
            actividades=actividades,
            imagen_principal_url=imagen,
            estado_destino=estado_destino,
            avisos=avisos,
        )
        if actual is None:
            return destino
        if actual.id_municipio != id_municipio:
            return replace(destino, id_destino=actual.id_destino, activo=actual.activo)
        return replace(
            destino,
            id_destino=actual.id_destino,
            activo=actual.activo,
            latitud=actual.latitud,
            longitud=actual.longitud,
            estado_coordenadas=actual.estado_coordenadas,
        )

    def _validar_municipio_habilitado(self, id_municipio: int) -> None:
        try:
            municipio = self._territorios.obtener_municipio(id_municipio)
        except Exception as error:
            raise PersistenciaDestinoError(self._mensaje_persistencia) from error
        if municipio is None or not municipio.habilitado:
            raise MunicipioHabilitadoNoEncontradoError()

    def _normalizar_tipos(self, tipos: list[str]) -> list[str]:
        """Cambia cada tipo por el código registrado en TIPO_TURISMO."""
        try:
            activos = {
                valor.codigo.casefold(): valor.codigo
                for valor in self._valores.listar_activos(TIPO_TURISMO)
            }
        except Exception as error:
            raise PersistenciaDestinoError(self._mensaje_persistencia) from error

        normalizados = []
        for tipo in tipos:
            codigo = activos.get(tipo.casefold())
            if codigo is None:
                raise DatosDestinoInvalidosError(
                    f"El tipo de turismo {tipo} no es un valor activo de la "
                    "categoría TIPO_TURISMO"
                )
            normalizados.append(codigo)
        return list(dict.fromkeys(normalizados))


# ── Validaciones de formato ──────────────────────────────────────────────


def _texto_obligatorio(valor: str | None, mensaje: str) -> str:
    if valor is None or not valor.strip():
        raise DatosDestinoInvalidosError(mensaje)
    return " ".join(valor.split())


def _validar_id_municipio(id_municipio: int | None) -> int:
    if id_municipio is None:
        raise DatosDestinoInvalidosError("El identificador del municipio es obligatorio")
    if (
        isinstance(id_municipio, bool)
        or not isinstance(id_municipio, int)
        or id_municipio <= 0
    ):
        raise DatosDestinoInvalidosError(
            "El identificador del municipio debe ser un entero positivo"
        )
    return id_municipio


def _validar_tipos_turismo(tipos: list[str] | None) -> list[str]:
    if not tipos:
        raise DatosDestinoInvalidosError(SIN_TIPOS_TURISMO)
    codigos = []
    for tipo in tipos:
        if not isinstance(tipo, str) or not tipo.strip():
            raise DatosDestinoInvalidosError(
                "Cada tipo de turismo debe ser un código de texto no vacío"
            )
        codigos.append(tipo.strip().upper())
    return codigos


def _validar_actividades(actividades: list[str] | None) -> list[ActividadDestino]:
    nombres: list[str] = []
    vistos: set[str] = set()
    for actividad in actividades or []:
        if not isinstance(actividad, str) or not actividad.strip():
            raise DatosDestinoInvalidosError(
                "Cada actividad debe ser un nombre de texto no vacío"
            )
        nombre = " ".join(actividad.split())
        if nombre.casefold() not in vistos:
            vistos.add(nombre.casefold())
            nombres.append(nombre)
    # El id de la actividad es su posición dentro del destino (como en HU-16).
    return [ActividadDestino(id=i, nombre=n) for i, n in enumerate(nombres, start=1)]


def _validar_imagen(url: str | None) -> str | None:
    if url is None or not url.strip():
        return None
    texto = url.strip()
    partes = urlparse(texto)
    if partes.scheme not in ("http", "https") or not partes.netloc or " " in texto:
        raise DatosDestinoInvalidosError(
            "La imagen principal debe ser una URL http o https válida"
        )
    return texto


def _validar_estado_destino(estado: str | None) -> str:
    if estado is None or not estado.strip():
        return ESTADO_DESTINO_ABIERTO
    codigo = estado.strip().upper()
    if codigo not in ESTADOS_DESTINO:
        raise DatosDestinoInvalidosError(
            "El estado del destino debe ser ABIERTO, RESTRINGIDO o CERRADO"
        )
    return codigo


def _validar_avisos(avisos: list[AvisoDestinoCreate] | None) -> tuple[AvisoDestino, ...]:
    validados = []
    for aviso in avisos or []:
        tipo = _texto_obligatorio(aviso.tipo, "Cada aviso debe indicar el tipo").upper()
        mensaje = _texto_obligatorio(aviso.mensaje, "Cada aviso debe indicar el mensaje")
        desde = _fecha(aviso.vigente_desde, "vigente_desde")
        hasta = _fecha(aviso.vigente_hasta, "vigente_hasta")
        if desde is not None and hasta is not None and hasta < desde:
            raise DatosDestinoInvalidosError(
                "La fecha vigente_hasta del aviso no puede ser anterior a vigente_desde"
            )
        # id_aviso=0: el repositorio asigna el id definitivo al guardar.
        validados.append(AvisoDestino(0, tipo, mensaje, desde, hasta))
    return tuple(validados)


def _fecha(valor: str | None, campo: str) -> date | None:
    if valor is None or not valor.strip():
        return None
    try:
        return date.fromisoformat(valor.strip())
    except ValueError as error:
        raise DatosDestinoInvalidosError(
            f"La fecha {campo} del aviso debe tener el formato YYYY-MM-DD"
        ) from error
