"""HU-45: el administrador pausa un ítem agotado (PAUSADO) y lo reactiva
(DISPONIBLE) cuando se restablece el insumo.

Un ítem que no está DISPONIBLE no se muestra en la carta (HU-43) ni entra a
pedidos nuevos o a la confirmación de un borrador (NEW-06); los pedidos ya
confirmados guardan su propia copia del ítem y no cambian.
"""

from collections.abc import Callable
from datetime import datetime
from typing import Any

from app.domain.entities.alimentacion import ESTADO_ITEM_DISPONIBLE, ESTADO_ITEM_PAUSADO
from app.domain.exceptions.disponibilidad_item import (
    DatosDisponibilidadInvalidosError,
    ItemCartaNoEncontradoError,
    PersistenciaDisponibilidadError,
)
from app.domain.interfaces.alimentacion import RestauranteRepository
from app.domain.models.disponibilidad_item import (
    MENSAJE_DISPONIBILIDAD_ACTUALIZADA,
    MENSAJE_DISPONIBILIDAD_SIN_CAMBIOS,
    DisponibilidadItemData,
    DisponibilidadItemResponse,
)
from app.services.use_cases.actualizar_estado_vehiculo import ahora_en_colombia


MAX_MOTIVO = 200


class ActualizarDisponibilidadItemUseCase:
    def __init__(
        self, restaurantes: RestauranteRepository, ahora: Callable[[], datetime] = ahora_en_colombia
    ) -> None:
        self._restaurantes = restaurantes
        self._ahora = ahora

    def ejecutar(self, id_item: int | str, disponible: Any, motivo: Any = None) -> DisponibilidadItemResponse:
        # 1. Formato (400).
        id_validado = _validar_id(id_item)
        if not isinstance(disponible, bool):
            raise DatosDisponibilidadInvalidosError(
                "El campo disponible es obligatorio y debe ser verdadero o falso"
            )
        motivo_validado = _validar_motivo(motivo)

        # 2. Ítem existente (404). Un ítem AGOTADO también se puede pausar o
        #    reactivar: solo DISPONIBLE y PAUSADO cuentan como "mismo estado".
        estado = ESTADO_ITEM_DISPONIBLE if disponible else ESTADO_ITEM_PAUSADO
        ahora = self._ahora()
        try:
            item, cambio = self._restaurantes.actualizar_disponibilidad(id_validado, estado, motivo_validado, ahora)
        except ItemCartaNoEncontradoError:
            raise
        except Exception as error:
            raise PersistenciaDisponibilidadError() from error

        # Sin cambios: se informa la última actualización (o ahora, si nunca se cambió).
        fecha = item.fecha_actualizacion or ahora
        return DisponibilidadItemResponse(
            mensaje=MENSAJE_DISPONIBILIDAD_ACTUALIZADA if cambio else MENSAJE_DISPONIBILIDAD_SIN_CAMBIOS,
            data=DisponibilidadItemData(
                id_item=item.id_item,
                nombre=item.nombre,
                disponible=item.disponible,
                estado=item.estado,
                motivo=item.motivo_disponibilidad,
                fecha_actualizacion=fecha.isoformat(timespec="seconds"),
            ),
        )


def _validar_id(id_item: int | str) -> int:
    if isinstance(id_item, str):
        texto = id_item.strip()
        id_item = int(texto) if texto.isascii() and texto.isdigit() else 0
    if isinstance(id_item, bool) or not isinstance(id_item, int) or id_item <= 0:
        raise DatosDisponibilidadInvalidosError("El identificador del ítem no es válido")
    return id_item


def _validar_motivo(motivo: Any) -> str | None:
    if motivo is None:
        return None
    if not isinstance(motivo, str):
        raise DatosDisponibilidadInvalidosError("El motivo debe ser texto")
    texto = " ".join(motivo.split())
    if len(texto) > MAX_MOTIVO:
        raise DatosDisponibilidadInvalidosError(f"El motivo no puede superar {MAX_MOTIVO} caracteres")
    return texto or None
