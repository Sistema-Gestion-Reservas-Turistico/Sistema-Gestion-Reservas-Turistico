"""HU-18: destinos activos, filtrados por tipo de turismo cuando se pide."""

from app.domain.entities.destino import Destino
from app.domain.exceptions.listado_destinos import (
    PersistenciaListadoDestinosError,
    TipoTurismoNoExisteError,
)
from app.domain.interfaces.destino import DestinoRepository
from app.domain.interfaces.territorio import TerritorioRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.domain.models.listado_destinos import (
    MENSAJE_DESTINOS,
    MENSAJE_SIN_DESTINOS,
    MENSAJE_SIN_DESTINOS_DEL_TIPO,
    DestinoListadoItem,
    ListadoDestinosData,
    ListadoDestinosResponse,
)
from app.domain.models.paquete_turistico import TIPO_TURISMO


class ConsultarDestinosPorTipoUseCase:
    def __init__(
        self,
        destinos: DestinoRepository,
        territorios: TerritorioRepository,
        valores: ValoresCategoriaRepository,
    ) -> None:
        self._destinos = destinos
        self._territorios = territorios
        self._valores = valores

    def ejecutar(self, tipo_turismo: str | None = None) -> ListadoDestinosResponse:
        try:
            # 1. Tipo contra el catálogo TIPO_TURISMO (400 si no existe o está inactivo).
            tipo = self._resolver_tipo(tipo_turismo)

            # 2. Destinos activos, con el tipo si se pidió.
            destinos = [
                destino
                for destino in self._destinos.listar_activos()
                if tipo is None or _tiene_tipo(destino, tipo)
            ]
            destinos.sort(key=lambda d: (d.nombre.casefold(), d.id_destino))
            items = [self._a_item(destino) for destino in destinos]
        except TipoTurismoNoExisteError:
            raise
        except Exception as error:
            raise PersistenciaListadoDestinosError() from error

        data = ListadoDestinosData(tipo_turismo=tipo, total=len(items), destinos=items)
        if items:
            return ListadoDestinosResponse(MENSAJE_DESTINOS, data, True)
        mensaje = MENSAJE_SIN_DESTINOS if tipo is None else MENSAJE_SIN_DESTINOS_DEL_TIPO
        return ListadoDestinosResponse(mensaje, data, False)

    def _resolver_tipo(self, tipo_turismo: str | None) -> str | None:
        """Código registrado en TIPO_TURISMO ("aventura" -> "AVENTURA"), o None."""
        if tipo_turismo is None or not tipo_turismo.strip():
            return None
        activos = {
            valor.codigo.casefold(): valor.codigo
            for valor in self._valores.listar_activos(TIPO_TURISMO)
        }
        codigo = activos.get(tipo_turismo.strip().casefold())
        if codigo is None:
            raise TipoTurismoNoExisteError()
        return codigo

    def _a_item(self, destino: Destino) -> DestinoListadoItem:
        jerarquia = self._territorios.obtener_jerarquia_municipio(destino.id_municipio)
        # Un municipio sin jerarquía completa no debería existir; si pasa, el
        # destino se muestra igual en vez de tumbar todo el listado.
        municipio, departamento = (
            (jerarquia[0].nombre, jerarquia[1].nombre) if jerarquia else ("", "")
        )
        return DestinoListadoItem(
            id_destino=destino.id_destino,
            nombre=destino.nombre,
            municipio=municipio,
            departamento=departamento,
            tipos_turismo=list(destino.tipos_turismo),
        )


def _tiene_tipo(destino: Destino, tipo: str) -> bool:
    return any(t.casefold() == tipo.casefold() for t in destino.tipos_turismo)
