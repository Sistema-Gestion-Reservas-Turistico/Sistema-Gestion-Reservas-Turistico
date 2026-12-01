import re
from datetime import date

from app.domain.entities.paquete_turistico import (
    ESTADO_BORRADOR,
    TIPOS_RECOMENDACION,
    PaqueteTuristico,
    Recomendacion,
)
from app.domain.exceptions.ficha_destino import DestinoActivoNoEncontradoError
from app.domain.exceptions.paquete_turistico import (
    DatosPaqueteInvalidosError,
    PaqueteDuplicadoError,
    PersistenciaPaqueteError,
)
from app.domain.interfaces.destino import DestinoRepository
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.domain.models.paquete_turistico import (
    NIVEL_EXIGENCIA,
    TIPO_TURISMO,
    EstructurarPaqueteCreate,
    EstructurarPaqueteResponse,
    RecomendacionCreate,
)


_FORMATO_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class EstructurarPaqueteTuristicoUseCase:
    """HU-46: crea la base de un paquete turístico en estado BORRADOR."""

    def __init__(
        self,
        paquetes: PaqueteTuristicoRepository,
        destinos: DestinoRepository,
        valores: ValoresCategoriaRepository,
    ) -> None:
        self._paquetes = paquetes
        self._destinos = destinos
        self._valores = valores

    def ejecutar(self, datos: EstructurarPaqueteCreate) -> EstructurarPaqueteResponse:
        # 1. Validaciones de los datos recibidos (400).
        nombre = self._texto_obligatorio(datos.nombre, "El nombre del paquete es obligatorio")
        id_destino = self._validar_id_destino(datos.id_destino)
        categoria = self._texto_obligatorio(datos.categoria, "La categoría es obligatoria")
        nivel = self._texto_obligatorio(
            datos.nivel_exigencia, "El nivel de exigencia es obligatorio"
        )
        fecha_inicio, fecha_fin = self._validar_fechas(datos.fecha_inicio, datos.fecha_fin)
        cupo_maximo = self._validar_cupo(datos.cupo_maximo)
        recomendaciones = _validar_recomendaciones(datos.recomendaciones)

        # 2. Validaciones contra datos registrados (404 / 400).
        self._validar_destino_activo(id_destino)
        codigo_categoria = self._valor_activo(
            TIPO_TURISMO,
            categoria,
            "La categoría indicada no es un valor activo de tipo de turismo",
        )
        codigo_nivel = self._valor_activo(
            NIVEL_EXIGENCIA,
            nivel,
            "El nivel de exigencia indicado no es un valor activo",
        )

        # 3. Creación en BORRADOR (409 si está duplicado).
        paquete = PaqueteTuristico(
            id_paquete=0,
            nombre=nombre,
            descripcion=(datos.descripcion or "").strip(),
            id_destino=id_destino,
            categoria=codigo_categoria,
            nivel_exigencia=codigo_nivel,
            fecha_inicio=fecha_inicio,
            fecha_fin=fecha_fin,
            cupo_maximo=cupo_maximo,
            condiciones=(datos.condiciones or "").strip(),
            estado=ESTADO_BORRADOR,
            recomendaciones=recomendaciones,
        )
        try:
            creado = self._paquetes.crear(paquete)
        except PaqueteDuplicadoError:
            raise
        except Exception as error:
            raise PersistenciaPaqueteError() from error
        return EstructurarPaqueteResponse.desde_paquete(creado)

    # ── Validaciones de entrada ──────────────────────────────────────────

    @staticmethod
    def _texto_obligatorio(valor: str | None, mensaje: str) -> str:
        if valor is None or not valor.strip():
            raise DatosPaqueteInvalidosError(mensaje)
        return valor.strip()

    @staticmethod
    def _validar_id_destino(id_destino: int | None) -> int:
        if id_destino is None:
            raise DatosPaqueteInvalidosError("El identificador del destino es obligatorio")
        if isinstance(id_destino, bool) or id_destino <= 0:
            raise DatosPaqueteInvalidosError(
                "El identificador del destino debe ser un entero positivo"
            )
        return id_destino

    @staticmethod
    def _validar_fechas(
        fecha_inicio: str | None, fecha_fin: str | None
    ) -> tuple[date, date]:
        if not (fecha_inicio or "").strip() or not (fecha_fin or "").strip():
            raise DatosPaqueteInvalidosError("Las fechas de inicio y fin son obligatorias")
        inicio = EstructurarPaqueteTuristicoUseCase._convertir_fecha(fecha_inicio, "inicio")
        fin = EstructurarPaqueteTuristicoUseCase._convertir_fecha(fecha_fin, "fin")
        if fin < inicio:
            raise DatosPaqueteInvalidosError(
                "La fecha de fin no puede ser anterior a la fecha de inicio"
            )
        return inicio, fin

    @staticmethod
    def _convertir_fecha(valor: str, nombre_campo: str) -> date:
        texto = valor.strip()
        try:
            if not _FORMATO_FECHA.match(texto):
                raise ValueError(texto)
            return date.fromisoformat(texto)
        except ValueError as error:
            raise DatosPaqueteInvalidosError(
                f"La fecha de {nombre_campo} debe tener el formato YYYY-MM-DD"
            ) from error

    @staticmethod
    def _validar_cupo(cupo_maximo: int | None) -> int:
        if (
            cupo_maximo is None
            or isinstance(cupo_maximo, bool)
            or not isinstance(cupo_maximo, int)
            or cupo_maximo <= 0
        ):
            raise DatosPaqueteInvalidosError(
                "El cupo máximo debe ser un entero mayor a 0"
            )
        return cupo_maximo

    # ── Validaciones contra repositorios ─────────────────────────────────

    def _validar_destino_activo(self, id_destino: int) -> None:
        try:
            destino = self._destinos.obtener_por_id(id_destino)
        except Exception as error:
            raise PersistenciaPaqueteError() from error
        if destino is None or not destino.activo:
            raise DestinoActivoNoEncontradoError()

    def _valor_activo(self, categoria: str, codigo: str, mensaje: str) -> str:
        """Devuelve el código tal como está registrado en parámetros."""
        try:
            activos = self._valores.listar_activos(categoria)
        except Exception as error:
            raise PersistenciaPaqueteError() from error
        for valor in activos:
            if valor.codigo.casefold() == codigo.casefold():
                return valor.codigo
        raise DatosPaqueteInvalidosError(mensaje)


def _validar_recomendaciones(
    recomendaciones: list[RecomendacionCreate] | None,
) -> tuple[Recomendacion, ...]:
    """Ropa, calzado y equipo sugerido (opcional). Quita las repetidas."""
    validadas: list[Recomendacion] = []
    vistas: set[tuple[str, str]] = set()
    for recomendacion in recomendaciones or []:
        tipo = (recomendacion.tipo or "").strip().upper()
        if tipo not in TIPOS_RECOMENDACION:
            raise DatosPaqueteInvalidosError(
                "El tipo de recomendación debe ser ROPA, CALZADO o EQUIPO"
            )
        descripcion = " ".join((recomendacion.descripcion or "").split())
        if not descripcion:
            raise DatosPaqueteInvalidosError("Cada recomendación debe tener una descripción")
        clave = (tipo, descripcion.casefold())
        if clave not in vistas:
            vistas.add(clave)
            validadas.append(Recomendacion(tipo, descripcion))
    return tuple(validadas)
