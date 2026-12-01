"""HU-54: temáticas del viaje con su ícono para la ficha del paquete."""

from app.domain.exceptions.distintivos_paquete import PersistenciaDistintivosError
from app.domain.exceptions.recomendaciones_paquete import (
    PaquetePublicadoNoEncontradoError,
)
from app.domain.interfaces.destino import DestinoRepository
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.domain.models.distintivos_paquete import (
    MENSAJE_DISTINTIVOS,
    MENSAJE_SIN_DISTINTIVOS,
    DistintivoItem,
    DistintivosPaqueteData,
    DistintivosPaqueteResponse,
    icono_de_distintivo,
)
from app.domain.models.paquete_turistico import TIPO_TURISMO
from app.services.validators.paquete import validar_id_paquete


class ConsultarDistintivosPaqueteUseCase:
    def __init__(
        self,
        paquetes: PaqueteTuristicoRepository,
        destinos: DestinoRepository,
        valores: ValoresCategoriaRepository,
    ) -> None:
        self._paquetes = paquetes
        self._destinos = destinos
        self._valores = valores

    def ejecutar(self, id_paquete: int | str) -> DistintivosPaqueteResponse:
        # 1. Identificador numérico (400).
        id_validado = validar_id_paquete(id_paquete)

        try:
            # 2. Paquete PUBLICADO (404).
            paquete = self._paquetes.obtener_por_id(id_validado)
            if paquete is None or not paquete.visible_para_clientes:
                raise PaquetePublicadoNoEncontradoError()

            # 3. Categoría del paquete + tipos de turismo de su destino.
            # Un destino inactivo se conserva en los paquetes ya creados (NEW-01),
            # así que sus tipos también cuentan.
            destino = self._destinos.obtener_por_id(paquete.id_destino)
            codigos = [paquete.categoria, *(destino.tipos_turismo if destino else [])]

            # 4. Solo códigos activos de TIPO_TURISMO, sin repetir.
            activos = {
                valor.codigo.casefold(): valor
                for valor in self._valores.listar_activos(TIPO_TURISMO)
            }
        except PaquetePublicadoNoEncontradoError:
            raise
        except Exception as error:
            raise PersistenciaDistintivosError() from error

        distintivos: list[DistintivoItem] = []
        vistos: set[str] = set()
        for codigo in codigos:
            valor = activos.get((codigo or "").casefold())
            if valor is None or valor.codigo in vistos:
                continue
            vistos.add(valor.codigo)
            distintivos.append(
                DistintivoItem(valor.codigo, valor.nombre, icono_de_distintivo(valor.codigo))
            )

        data = DistintivosPaqueteData(paquete.id_paquete, len(distintivos), distintivos)
        if not distintivos:
            return DistintivosPaqueteResponse(MENSAJE_SIN_DISTINTIVOS, data, False)
        return DistintivosPaqueteResponse(MENSAJE_DISTINTIVOS, data, True)
