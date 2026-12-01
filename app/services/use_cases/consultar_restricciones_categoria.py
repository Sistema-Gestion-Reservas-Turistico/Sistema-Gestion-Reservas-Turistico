"""HU-55: restricciones y rango de edad sugerido de una categoría de viaje."""

import re

from app.domain.exceptions.catalogo_paquetes import CategoriaCatalogoInexistenteError
from app.domain.exceptions.restricciones_categoria import (
    FormatoCategoriaInvalidoError,
    PersistenciaRestriccionesError,
)
from app.domain.interfaces.restricciones_categoria import RestriccionesCategoriaRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.domain.models.paquete_turistico import TIPO_TURISMO
from app.domain.models.restricciones_categoria import (
    MENSAJE_RESTRICCIONES,
    MENSAJE_SIN_RESTRICCIONES,
    RestriccionesCategoriaData,
    RestriccionesCategoriaResponse,
)


FORMATO_CATEGORIA = re.compile(r"^[A-Z0-9_]+$")


class ConsultarRestriccionesCategoriaUseCase:
    def __init__(
        self,
        restricciones: RestriccionesCategoriaRepository,
        valores: ValoresCategoriaRepository,
    ) -> None:
        self._restricciones = restricciones
        self._valores = valores

    def ejecutar(self, categoria: str) -> RestriccionesCategoriaResponse:
        # 1. Formato: solo mayúsculas, números y guion bajo (400).
        if not isinstance(categoria, str) or not FORMATO_CATEGORIA.fullmatch(categoria):
            raise FormatoCategoriaInvalidoError()

        try:
            # 2. Valor activo de TIPO_TURISMO (404).
            existe = any(
                valor.codigo.casefold() == categoria.casefold()
                for valor in self._valores.listar_activos(TIPO_TURISMO)
            )
            if not existe:
                raise CategoriaCatalogoInexistenteError()

            # 3. Restricciones y rango de edad registrados.
            registradas = self._restricciones.obtener(categoria)
        except CategoriaCatalogoInexistenteError:
            raise
        except Exception as error:
            raise PersistenciaRestriccionesError() from error

        data = RestriccionesCategoriaData(
            categoria=categoria,
            edad_minima=registradas.edad_minima if registradas else None,
            edad_maxima_sugerida=registradas.edad_maxima_sugerida if registradas else None,
            restricciones=list(registradas.restricciones) if registradas else [],
        )
        if not data.restricciones:
            return RestriccionesCategoriaResponse(MENSAJE_SIN_RESTRICCIONES, data, False)
        return RestriccionesCategoriaResponse(MENSAJE_RESTRICCIONES, data, True)
