"""HU-37: el guía registra un consumo adicional de un huésped de su tour y
obtiene el total acumulado de cargos del huésped."""

from typing import Any

from app.domain.entities.huesped import CargoHuesped
from app.domain.exceptions.cargo_huesped import (
    DatosCargoInvalidosError,
    EstadoCuentaCerradoError,
    HuespedDelGuiaNoEncontradoError,
    PersistenciaCargoError,
)
from app.domain.interfaces.huesped import HuespedRepository
from app.domain.models.cargo_huesped import (
    MENSAJE_CARGO_REGISTRADO,
    CargoHuespedData,
    CargoHuespedResponse,
    RegistrarCargoCreate,
)


LONGITUD_MAXIMA_CONCEPTO = 100
MENSAJE_MONTO_INVALIDO = "El monto debe ser un número mayor a 0"


class RegistrarCargoHuespedUseCase:
    def __init__(self, huespedes: HuespedRepository) -> None:
        self._huespedes = huespedes

    def ejecutar(self, id_huesped: int | str, id_guia: int, datos: RegistrarCargoCreate) -> CargoHuespedResponse:
        # 1. Formato (400).
        id_huesped = validar_id_huesped(id_huesped)
        concepto = validar_concepto(datos.concepto)
        monto = validar_monto(datos.monto)

        try:
            # 2. Huésped de un tour del guía (404).
            huesped = self._huespedes.obtener(id_huesped)
            if huesped is None or not huesped.es_del_guia(id_guia):
                raise HuespedDelGuiaNoEncontradoError()
            # 3. Cuenta abierta (409) y registro, en un solo paso.
            cargo, total = self._huespedes.registrar_cargo(
                CargoHuesped(id_cargo=0, id_huesped=id_huesped, concepto=concepto, monto=monto)
            )
        except (HuespedDelGuiaNoEncontradoError, EstadoCuentaCerradoError):
            raise
        except Exception as error:
            raise PersistenciaCargoError() from error

        return CargoHuespedResponse(
            mensaje=MENSAJE_CARGO_REGISTRADO,
            data=CargoHuespedData(
                id_cargo=cargo.id_cargo,
                id_huesped=cargo.id_huesped,
                concepto=cargo.concepto,
                monto=cargo.monto,
                total_cargos=total,
                moneda=cargo.moneda,
            ),
        )


def validar_id_huesped(id_huesped: int | str) -> int:
    if isinstance(id_huesped, str):
        texto = id_huesped.strip()
        id_huesped = int(texto) if texto.isascii() and texto.isdigit() else 0
    if isinstance(id_huesped, bool) or not isinstance(id_huesped, int) or id_huesped <= 0:
        raise DatosCargoInvalidosError("El identificador del huésped no es válido")
    return id_huesped


def validar_concepto(concepto: Any) -> str:
    if concepto is not None and not isinstance(concepto, str):
        raise DatosCargoInvalidosError("El concepto del cargo debe ser texto")
    texto = " ".join(concepto.split()) if concepto else ""
    if not texto:
        raise DatosCargoInvalidosError("Debe indicar el concepto del cargo")
    if len(texto) > LONGITUD_MAXIMA_CONCEPTO:
        raise DatosCargoInvalidosError(
            f"El concepto del cargo no puede superar {LONGITUD_MAXIMA_CONCEPTO} caracteres"
        )
    return texto


def validar_monto(monto: Any) -> int:
    """Número mayor a 0, en pesos: 35000 o 35000.0 sí; 35000.5 no."""
    if isinstance(monto, bool) or not isinstance(monto, (int, float)) or not monto > 0:
        raise DatosCargoInvalidosError(MENSAJE_MONTO_INVALIDO)
    if isinstance(monto, float) and not monto.is_integer():
        raise DatosCargoInvalidosError("El monto debe ser un valor entero en pesos colombianos (COP)")
    return int(monto)
