"""Validaciones comunes al registro (POST) y la edición (PUT) de alojamientos."""

import math
from urllib.parse import urlparse

from app.domain.entities.alojamiento import (
    ESTADO_ALOJAMIENTO_ACTIVO,
    Alojamiento,
    HabitacionAlojamiento,
)
from app.domain.exceptions.alojamiento import (
    DatosAlojamientoInvalidosError,
    IdentificadorAlojamientoInvalidoError,
    MunicipioHabilitadoNoEncontradoError,
    PersistenciaAlojamientoError,
)
from app.domain.interfaces.territorio import TerritorioRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.domain.models.alojamiento import AlojamientoCreate, HabitacionCreate
from app.domain.models.parametros_alojamiento_alimentacion import TIPO_HABITACION


SIN_HABITACIONES = (
    "El alojamiento debe tener al menos un tipo de habitación con cantidad mayor a 0"
)


class ValidadorAlojamiento:
    def __init__(
        self,
        territorios: TerritorioRepository,
        valores: ValoresCategoriaRepository,
        mensaje_persistencia: str,
    ) -> None:
        self._territorios = territorios
        self._valores = valores
        self._mensaje_persistencia = mensaje_persistencia

    def construir(
        self,
        datos: AlojamientoCreate,
        id_alojamiento: int = 0,
        estado: str = ESTADO_ALOJAMIENTO_ACTIVO,
    ) -> Alojamiento:
        """Valida los datos y devuelve la entidad lista para guardar.

        Primero el formato (400), luego el municipio (404) y por último los
        tipos de habitación contra parámetros (400).
        """
        nombre = _texto_obligatorio(datos.nombre, "El nombre del alojamiento es obligatorio")
        direccion = _texto_obligatorio(datos.direccion, "La dirección es obligatoria")
        id_municipio = _validar_id_municipio(datos.id_municipio)
        habitaciones = _validar_habitaciones(datos.habitaciones)
        latitud, longitud = _validar_coordenadas(datos.latitud, datos.longitud)
        servicios = _validar_servicios(datos.servicios)
        imagenes = _validar_imagenes(datos.imagenes)

        self._validar_municipio_habilitado(id_municipio)
        habitaciones = self._normalizar_tipos(habitaciones)

        return Alojamiento(
            id_alojamiento=id_alojamiento,
            nombre=" ".join(nombre.split()),
            descripcion=(datos.descripcion or "").strip(),
            direccion=direccion,
            id_municipio=id_municipio,
            latitud=latitud,
            longitud=longitud,
            servicios=servicios,
            habitaciones=habitaciones,
            imagenes=imagenes,
            estado=estado,
        )

    def _validar_municipio_habilitado(self, id_municipio: int) -> None:
        try:
            municipio = self._territorios.obtener_municipio(id_municipio)
        except Exception as error:
            raise PersistenciaAlojamientoError(self._mensaje_persistencia) from error
        if municipio is None or not municipio.habilitado:
            raise MunicipioHabilitadoNoEncontradoError()

    def _normalizar_tipos(
        self, habitaciones: tuple[HabitacionAlojamiento, ...]
    ) -> tuple[HabitacionAlojamiento, ...]:
        """Cambia cada tipo por el código registrado en TIPO_HABITACION."""
        try:
            activos = {
                valor.codigo.casefold(): valor.codigo
                for valor in self._valores.listar_activos(TIPO_HABITACION)
            }
        except Exception as error:
            raise PersistenciaAlojamientoError(self._mensaje_persistencia) from error

        normalizadas = []
        for habitacion in habitaciones:
            codigo = activos.get(habitacion.tipo_habitacion.casefold())
            if codigo is None:
                raise DatosAlojamientoInvalidosError(
                    f"El tipo de habitación {habitacion.tipo_habitacion} no es un "
                    "valor activo de la categoría TIPO_HABITACION"
                )
            normalizadas.append(
                HabitacionAlojamiento(
                    tipo_habitacion=codigo,
                    cantidad=habitacion.cantidad,
                    capacidad_personas=habitacion.capacidad_personas,
                    precio_noche=habitacion.precio_noche,
                )
            )
        return tuple(normalizadas)


# ── Validaciones de formato ──────────────────────────────────────────────


def _texto_obligatorio(valor: str | None, mensaje: str) -> str:
    if valor is None or not valor.strip():
        raise DatosAlojamientoInvalidosError(mensaje)
    return valor.strip()


def _entero_positivo(valor: object) -> bool:
    return isinstance(valor, int) and not isinstance(valor, bool) and valor > 0


def _validar_id_municipio(id_municipio: int | None) -> int:
    if id_municipio is None:
        raise DatosAlojamientoInvalidosError("El identificador del municipio es obligatorio")
    if not _entero_positivo(id_municipio):
        raise DatosAlojamientoInvalidosError(
            "El identificador del municipio debe ser un entero positivo"
        )
    return id_municipio


def _validar_habitaciones(
    habitaciones: list[HabitacionCreate] | None,
) -> tuple[HabitacionAlojamiento, ...]:
    if not habitaciones:
        raise DatosAlojamientoInvalidosError(SIN_HABITACIONES)

    validadas: list[HabitacionAlojamiento] = []
    vistos: set[str] = set()
    for habitacion in habitaciones:
        tipo = _texto_obligatorio(
            habitacion.tipo_habitacion,
            "Cada habitación debe indicar el tipo de habitación",
        ).upper()
        if tipo in vistos:
            raise DatosAlojamientoInvalidosError(
                f"El tipo de habitación {tipo} está repetido"
            )
        vistos.add(tipo)
        if not _entero_positivo(habitacion.cantidad):
            raise DatosAlojamientoInvalidosError(
                "La cantidad de habitaciones debe ser un entero mayor a 0"
            )
        if not _entero_positivo(habitacion.capacidad_personas):
            raise DatosAlojamientoInvalidosError(
                "La capacidad de personas debe ser un entero mayor a 0"
            )
        precio = habitacion.precio_noche
        if (
            precio is None
            or isinstance(precio, bool)
            or not isinstance(precio, (int, float))
            or not math.isfinite(precio)
            or precio <= 0
        ):
            raise DatosAlojamientoInvalidosError(
                "El precio por noche debe ser un número mayor a 0"
            )
        validadas.append(
            HabitacionAlojamiento(
                tipo_habitacion=tipo,
                cantidad=habitacion.cantidad,
                capacidad_personas=habitacion.capacidad_personas,
                precio_noche=float(precio),
            )
        )
    return tuple(validadas)


def _validar_coordenadas(
    latitud: float | None, longitud: float | None
) -> tuple[float | None, float | None]:
    if latitud is None and longitud is None:
        return None, None
    if latitud is None or longitud is None:
        raise DatosAlojamientoInvalidosError(
            "La latitud y la longitud deben enviarse juntas"
        )
    if not -90 <= latitud <= 90:
        raise DatosAlojamientoInvalidosError("La latitud debe estar entre -90 y 90")
    if not -180 <= longitud <= 180:
        raise DatosAlojamientoInvalidosError("La longitud debe estar entre -180 y 180")
    return float(latitud), float(longitud)


def _validar_servicios(servicios: list[str] | None) -> tuple[str, ...]:
    # El catálogo de servicios (WIFI, PISCINA...) aún no existe en
    # parámetros (HU-04); por ahora solo se normalizan los códigos.
    codigos: list[str] = []
    for servicio in servicios or []:
        if not isinstance(servicio, str) or not servicio.strip():
            raise DatosAlojamientoInvalidosError(
                "Cada servicio debe ser un código de texto no vacío"
            )
        codigos.append(servicio.strip().upper())
    return tuple(dict.fromkeys(codigos))


def _validar_imagenes(imagenes: list[str] | None) -> tuple[str, ...]:
    urls: list[str] = []
    for imagen in imagenes or []:
        texto = imagen.strip() if isinstance(imagen, str) else ""
        partes = urlparse(texto)
        if partes.scheme not in ("http", "https") or not partes.netloc or " " in texto:
            raise DatosAlojamientoInvalidosError(
                "Cada imagen debe ser una URL http o https válida"
            )
        urls.append(texto)
    return tuple(dict.fromkeys(urls))


def validar_id_alojamiento(id_alojamiento: int | str) -> int:
    """Identificador de alojamiento de la URL: entero positivo ("abc" -> 400)."""
    if isinstance(id_alojamiento, bool):
        raise IdentificadorAlojamientoInvalidoError()
    if isinstance(id_alojamiento, str):
        texto = id_alojamiento.strip()
        if not texto.isascii() or not texto.isdigit():
            raise IdentificadorAlojamientoInvalidoError()
        id_alojamiento = int(texto)
    if not isinstance(id_alojamiento, int) or id_alojamiento <= 0:
        raise IdentificadorAlojamientoInvalidoError()
    return id_alojamiento
