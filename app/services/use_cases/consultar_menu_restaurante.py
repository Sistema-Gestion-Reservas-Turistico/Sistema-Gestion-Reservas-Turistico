"""HU-43: carta del restaurante con etiquetas de dieta y alérgenos.

HU-44: mientras un menú especial está VIGENTE, el ítem muestra su precio
especial; al vencer vuelve al precio regular.
"""

from collections.abc import Callable
from datetime import date

from app.domain.entities.menu_especial import precios_especiales_vigentes

from app.domain.exceptions.alimentacion_paquete import RestauranteNoEncontradoError
from app.domain.exceptions.menu_restaurante import (
    DatosMenuInvalidosError,
    EtiquetaDietaInexistenteError,
    PersistenciaMenuError,
)
from app.domain.interfaces.alimentacion import RestauranteRepository
from app.domain.interfaces.menu_especial import MenuEspecialRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.domain.models.menu_restaurante import (
    MENSAJE_CARTA,
    MENSAJE_SIN_ITEMS,
    MENSAJE_SIN_ITEMS_ETIQUETA,
    CartaRestauranteData,
    CartaRestauranteResponse,
    EtiquetaDieta,
    ItemCarta,
)
from app.domain.models.parametros_alojamiento_alimentacion import RESTRICCION_ALIMENTARIA
from app.domain.models.servicios_alojamiento import nombre_legible
from app.services.use_cases.consultar_avisos_destino import hoy_en_colombia


class ConsultarMenuRestauranteUseCase:
    def __init__(
        self,
        restaurantes: RestauranteRepository,
        valores: ValoresCategoriaRepository,
        menus_especiales: MenuEspecialRepository | None = None,
        hoy: Callable[[], date] = hoy_en_colombia,
    ) -> None:
        self._restaurantes = restaurantes
        self._valores = valores
        self._menus_especiales = menus_especiales
        self._hoy = hoy

    def ejecutar(
        self, id_restaurante: int | str | None, etiqueta: str | None = None
    ) -> CartaRestauranteResponse:
        # 1. Formato (400).
        id_validado = _validar_id_restaurante(id_restaurante)

        try:
            # 2. Etiqueta en RESTRICCION_ALIMENTARIA (400) y restaurante activo (404).
            catalogo = {
                valor.codigo.casefold(): valor
                for valor in self._valores.listar(RESTRICCION_ALIMENTARIA)
            }
            filtro = _resolver_etiqueta(catalogo, etiqueta)
            restaurante = self._restaurantes.obtener_por_id(id_validado)
            if restaurante is None or not restaurante.activo:
                raise RestauranteNoEncontradoError()
            especiales = self._precios_especiales_vigentes(id_validado)
        except (EtiquetaDietaInexistenteError, RestauranteNoEncontradoError):
            raise
        except Exception as error:
            raise PersistenciaMenuError() from error

        # 3. Solo ítems DISPONIBLES (los PAUSADOS en HU-45 no se muestran).
        items = [
            ItemCarta(
                id_item=item.id_item,
                nombre=item.nombre,
                precio=precio_json(especiales.get(item.id_item, item.precio)),
                etiquetas_dieta=[
                    EtiquetaDieta(codigo, _nombre_etiqueta(catalogo, codigo))
                    for codigo in item.etiquetas_dieta
                ],
                alergenos=list(item.alergenos),
            )
            # Orden de la carta (HU-41); sin posición definida, por id.
            for item in sorted(restaurante.menu, key=lambda i: (i.orden or float("inf"), i.id_item))
            if item.disponible and (filtro is None or item.tiene_etiqueta(filtro))
        ]

        data = CartaRestauranteData(restaurante.id_restaurante, filtro, len(items), items)
        if items:
            return CartaRestauranteResponse(MENSAJE_CARTA, data, True)
        mensaje = MENSAJE_SIN_ITEMS if filtro is None else MENSAJE_SIN_ITEMS_ETIQUETA
        return CartaRestauranteResponse(mensaje, data, False)


    def _precios_especiales_vigentes(self, id_restaurante: int) -> dict[int, float]:
        if self._menus_especiales is None:
            return {}
        return precios_especiales_vigentes(
            self._menus_especiales.listar_por_restaurante(id_restaurante), self._hoy()
        )


def precio_json(precio: float) -> int | float:
    """32000.0 -> 32000; 32000.5 se deja con decimales."""
    return int(precio) if precio == int(precio) else float(precio)


def _validar_id_restaurante(id_restaurante: int | str | None) -> int:
    if id_restaurante is None or (isinstance(id_restaurante, str) and not id_restaurante.strip()):
        raise DatosMenuInvalidosError("Debe indicar el restaurante")
    if isinstance(id_restaurante, str):
        texto = id_restaurante.strip()
        id_restaurante = int(texto) if texto.isascii() and texto.isdigit() else 0
    if isinstance(id_restaurante, bool) or not isinstance(id_restaurante, int) or id_restaurante <= 0:
        raise DatosMenuInvalidosError("El identificador del restaurante debe ser un entero positivo")
    return id_restaurante


def _resolver_etiqueta(catalogo: dict, etiqueta: str | None) -> str | None:
    """Código activo de RESTRICCION_ALIMENTARIA ("vegetariana" -> "VEGETARIANA")."""
    if etiqueta is None or not etiqueta.strip():
        return None
    valor = catalogo.get(etiqueta.strip().casefold())
    if valor is None or not valor.activo:
        raise EtiquetaDietaInexistenteError()
    return valor.codigo


def _nombre_etiqueta(catalogo: dict, codigo: str) -> str:
    valor = catalogo.get(codigo.casefold())
    return valor.nombre if valor is not None else nombre_legible(codigo)
