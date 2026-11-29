"""HU-51: catálogo de paquetes publicados, opcionalmente filtrado por categoría."""

from app.domain.exceptions.catalogo_paquetes import (
    CategoriaCatalogoInexistenteError,
    PersistenciaCatalogoPaquetesError,
)
from app.domain.interfaces.destino import DestinoRepository
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.domain.models.catalogo_paquetes import (
    MENSAJE_CATALOGO_EXITOSO,
    MENSAJE_SIN_PAQUETES,
    MENSAJE_SIN_PAQUETES_CATEGORIA,
    CatalogoPaquetesData,
    CatalogoPaquetesResponse,
    PaqueteCatalogoItem,
)
from app.domain.models.paquete_turistico import TIPO_TURISMO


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

    def ejecutar(self, categoria: str | None = None) -> CatalogoPaquetesResponse:
        codigo = self._validar_categoria(categoria)

        try:
            publicados = [
                paquete
                for paquete in self._paquetes.listar()
                if paquete.visible_para_clientes
                and (codigo is None or paquete.categoria == codigo)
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
            raise PersistenciaCatalogoPaquetesError() from error

        data = CatalogoPaquetesData(categoria=codigo, total=len(items), paquetes=items)
        if not items:
            mensaje = MENSAJE_SIN_PAQUETES_CATEGORIA if codigo else MENSAJE_SIN_PAQUETES
            return CatalogoPaquetesResponse(mensaje=mensaje, data=data, success=False)
        return CatalogoPaquetesResponse(mensaje=MENSAJE_CATALOGO_EXITOSO, data=data, success=True)

    def _validar_categoria(self, categoria: str | None) -> str | None:
        """Devuelve el código registrado (AVENTURA) o None si no se filtra."""
        if categoria is None or not categoria.strip():
            return None
        try:
            activos = self._valores.listar_activos(TIPO_TURISMO)
        except Exception as error:
            raise PersistenciaCatalogoPaquetesError() from error
        buscado = categoria.strip().casefold()
        for valor in activos:
            if valor.codigo.casefold() == buscado:
                return valor.codigo
        raise CategoriaCatalogoInexistenteError()

    def _nombre_destino(self, id_destino: int) -> str:
        destino = self._destinos.obtener_por_id(id_destino)
        return destino.nombre if destino is not None else ""


def _precio_json(precio) -> int | float | None:
    """23205000 se muestra como entero; 23205000.50 conserva los centavos."""
    if precio is None:
        return None
    return int(precio) if precio == int(precio) else float(precio)
