"""Catálogo de paquetes publicados (HU-51), filtrable por categoría y por
nivel de exigencia física (HU-52). Un solo filtro para ambos criterios."""

from app.domain.exceptions.catalogo_paquetes import (
    CategoriaCatalogoInexistenteError,
    NivelExigenciaInexistenteError,
    PersistenciaCatalogoPaquetesError,
)
from app.domain.interfaces.destino import DestinoRepository
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.domain.models.catalogo_paquetes import (
    MENSAJE_CATALOGO_EXIGENCIA,
    MENSAJE_CATALOGO_EXITOSO,
    MENSAJE_SIN_PAQUETES,
    MENSAJE_SIN_PAQUETES_CATEGORIA,
    MENSAJE_SIN_PAQUETES_CATEGORIA_Y_EXIGENCIA,
    MENSAJE_SIN_PAQUETES_EXIGENCIA,
    CatalogoPaquetesData,
    CatalogoPaquetesResponse,
    PaqueteCatalogoItem,
)
from app.domain.models.paquete_turistico import NIVEL_EXIGENCIA, TIPO_TURISMO


class ConsultarCatalogoPaquetesUseCase:
    def __init__(
        self,
        paquetes: PaqueteTuristicoRepository,
        destinos: DestinoRepository,
        valores: ValoresCategoriaRepository,
    ) -> None:
        self._paquetes = paquetes
        self._destinos = destinos
        self._valores = valores

    def ejecutar(
        self, categoria: str | None = None, nivel_exigencia: str | None = None
    ) -> CatalogoPaquetesResponse:
        por_exigencia = not _vacio(nivel_exigencia)
        mensaje_falla = (
            PersistenciaCatalogoPaquetesError.EXIGENCIA
            if por_exigencia
            else PersistenciaCatalogoPaquetesError.CATALOGO
        )

        codigo = self._codigo_activo(
            TIPO_TURISMO, categoria, CategoriaCatalogoInexistenteError, mensaje_falla
        )
        nivel = self._codigo_activo(
            NIVEL_EXIGENCIA, nivel_exigencia, NivelExigenciaInexistenteError, mensaje_falla
        )

        try:
            publicados = [
                paquete
                for paquete in self._paquetes.listar()
                if paquete.visible_para_clientes
                and (codigo is None or paquete.categoria == codigo)
                and (nivel is None or paquete.nivel_exigencia == nivel)
            ]
            publicados.sort(key=lambda p: (p.fecha_inicio, p.nombre.casefold(), p.id_paquete))
            items = [
                PaqueteCatalogoItem(
                    id_paquete=paquete.id_paquete,
                    nombre=paquete.nombre,
                    categoria=paquete.categoria,
                    nivel_exigencia=paquete.nivel_exigencia,
                    destino=self._nombre_destino(paquete.id_destino),
                    duracion_dias=paquete.duracion_dias,
                    fecha_inicio=paquete.fecha_inicio.isoformat(),
                    precio=_precio_json(paquete.precio),
                )
                for paquete in publicados
            ]
        except Exception as error:
            raise PersistenciaCatalogoPaquetesError(mensaje_falla) from error

        data = CatalogoPaquetesData(
            categoria=codigo, total=len(items), paquetes=items, nivel_exigencia=nivel
        )
        if items:
            mensaje = MENSAJE_CATALOGO_EXIGENCIA if nivel else MENSAJE_CATALOGO_EXITOSO
            return CatalogoPaquetesResponse(mensaje=mensaje, data=data, success=True)
        return CatalogoPaquetesResponse(
            mensaje=_mensaje_sin_paquetes(codigo, nivel), data=data, success=False
        )

    def _codigo_activo(self, clave: str, valor: str | None, error_inexistente, mensaje_falla):
        """Código registrado en la categoría de parámetros, o None si no se filtra."""
        if _vacio(valor):
            return None
        try:
            activos = self._valores.listar_activos(clave)
        except Exception as error:
            raise PersistenciaCatalogoPaquetesError(mensaje_falla) from error
        buscado = valor.strip().casefold()
        for registrado in activos:
            if registrado.codigo.casefold() == buscado:
                return registrado.codigo
        raise error_inexistente()

    def _nombre_destino(self, id_destino: int) -> str:
        destino = self._destinos.obtener_por_id(id_destino)
        return destino.nombre if destino is not None else ""


def _vacio(valor: str | None) -> bool:
    return valor is None or not valor.strip()


def _mensaje_sin_paquetes(categoria: str | None, nivel: str | None) -> str:
    if categoria and nivel:
        return MENSAJE_SIN_PAQUETES_CATEGORIA_Y_EXIGENCIA
    if nivel:
        return MENSAJE_SIN_PAQUETES_EXIGENCIA
    if categoria:
        return MENSAJE_SIN_PAQUETES_CATEGORIA
    return MENSAJE_SIN_PAQUETES


def _precio_json(precio) -> int | float | None:
    """23205000 se muestra como entero; 23205000.50 conserva los centavos."""
    if precio is None:
        return None
    return int(precio) if precio == int(precio) else float(precio)
