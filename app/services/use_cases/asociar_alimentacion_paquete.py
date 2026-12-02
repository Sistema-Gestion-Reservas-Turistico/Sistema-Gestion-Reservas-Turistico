"""HU-49: asocia un restaurante aliado y un tipo de alimentación a un paquete.

El plan es opcional (un paquete puede publicarse sin él) y reemplaza al
anterior si ya existía. Si el paquete tiene plan, NEW-07 exige su costo.
"""

from app.domain.entities.alimentacion import ESTADO_PLAN_ASIGNADO, PlanAlimentacion
from app.domain.entities.paquete_turistico import ESTADO_BORRADOR
from app.domain.exceptions.alimentacion_paquete import (
    DatosAlimentacionInvalidosError,
    MenuNoDisponibleError,
    PaqueteNoEditableAlimentacionError,
    PersistenciaAlimentacionError,
    RestauranteNoEncontradoError,
)
from app.domain.exceptions.paquete_turistico import PaqueteNoEncontradoError
from app.domain.interfaces.alimentacion import DisponibilidadMenuService, RestauranteRepository
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.domain.interfaces.tarifas_paquete import PlanAlimentacionRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.domain.models.alimentacion_paquete import (
    MENSAJE_PLAN_ASOCIADO,
    AlimentacionPaqueteData,
    AlimentacionPaqueteResponse,
    AsociarAlimentacionCreate,
)
from app.domain.models.parametros_alojamiento_alimentacion import TIPO_ALIMENTACION
from app.services.validators.paquete import validar_id_paquete


class AsociarAlimentacionPaqueteUseCase:
    def __init__(
        self,
        paquetes: PaqueteTuristicoRepository,
        restaurantes: RestauranteRepository,
        valores: ValoresCategoriaRepository,
        menu: DisponibilidadMenuService,
        planes: PlanAlimentacionRepository,
    ) -> None:
        self._paquetes = paquetes
        self._restaurantes = restaurantes
        self._valores = valores
        self._menu = menu
        self._planes = planes

    def ejecutar(
        self, id_paquete: int | str, datos: AsociarAlimentacionCreate
    ) -> AlimentacionPaqueteResponse:
        # 1. Formato de la solicitud (400).
        id_paquete = validar_id_paquete(id_paquete)
        id_restaurante, tipo = _validar_cuerpo(datos)

        try:
            # 2. Paquete existente (404) en BORRADOR (409).
            paquete = self._paquetes.obtener_por_id(id_paquete)
            if paquete is None:
                raise PaqueteNoEncontradoError()
            if paquete.estado != ESTADO_BORRADOR:
                raise PaqueteNoEditableAlimentacionError()

            # 3. Días entre 1 y la duración del paquete (por defecto, la duración).
            dias = _validar_dias(datos.dias, paquete.duracion_dias)

            # 4. Tipo activo en TIPO_ALIMENTACION (400) y restaurante activo (404).
            codigo = _codigo_activo(self._valores, tipo)
            restaurante = self._restaurantes.obtener_por_id(id_restaurante)
            if restaurante is None or not restaurante.activo:
                raise RestauranteNoEncontradoError()

            # 5. API_INT_ValidaMenu: ítems DISPONIBLES del tipo pedido (409).
            if not self._menu.tiene_menu_disponible(id_restaurante, codigo):
                raise MenuNoDisponibleError()

            # 6. Registro (reemplaza el plan anterior).
            plan = self._planes.guardar(
                PlanAlimentacion(
                    id_paquete=paquete.id_paquete,
                    id_restaurante=restaurante.id_restaurante,
                    tipo_alimentacion=codigo,
                    dias=dias,
                    estado_asignacion=ESTADO_PLAN_ASIGNADO,
                )
            )
        except (
            PaqueteNoEncontradoError,
            PaqueteNoEditableAlimentacionError,
            DatosAlimentacionInvalidosError,
            RestauranteNoEncontradoError,
            MenuNoDisponibleError,
        ):
            raise
        except Exception as error:
            raise PersistenciaAlimentacionError() from error

        return AlimentacionPaqueteResponse(
            mensaje=MENSAJE_PLAN_ASOCIADO,
            data=AlimentacionPaqueteData(
                id_paquete=plan.id_paquete,
                id_restaurante=plan.id_restaurante,
                nombre_restaurante=restaurante.nombre,
                tipo_alimentacion=plan.tipo_alimentacion,
                dias=plan.dias,
                estado_asignacion=plan.estado_asignacion,
            ),
        )


def _entero_positivo(valor: object) -> bool:
    return isinstance(valor, int) and not isinstance(valor, bool) and valor > 0


def _validar_cuerpo(datos: AsociarAlimentacionCreate) -> tuple[int, str]:
    tipo = (datos.tipo_alimentacion or "").strip() if isinstance(datos.tipo_alimentacion, str) else ""
    if datos.id_restaurante is None or not tipo:
        raise DatosAlimentacionInvalidosError(
            "Debe indicar el restaurante y el tipo de alimentación"
        )
    if not _entero_positivo(datos.id_restaurante):
        raise DatosAlimentacionInvalidosError(
            "El identificador del restaurante debe ser un entero positivo"
        )
    if datos.dias is not None and not _entero_positivo(datos.dias):
        raise DatosAlimentacionInvalidosError(
            "Los días del plan de alimentación deben ser un entero mayor a 0"
        )
    return datos.id_restaurante, tipo


def _validar_dias(dias: int | None, duracion: int) -> int:
    if dias is None:
        return duracion
    if dias > duracion:
        raise DatosAlimentacionInvalidosError(
            "Los días del plan de alimentación no pueden superar la duración del paquete"
        )
    return dias


def _codigo_activo(valores: ValoresCategoriaRepository, tipo: str) -> str:
    for valor in valores.listar_activos(TIPO_ALIMENTACION):
        if valor.codigo.casefold() == tipo.casefold():
            return valor.codigo
    raise DatosAlimentacionInvalidosError(
        "El tipo de alimentación indicado no es un valor activo de TIPO_ALIMENTACION"
    )
