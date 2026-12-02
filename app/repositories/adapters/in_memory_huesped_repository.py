from collections.abc import Iterable
from dataclasses import replace
from threading import Lock

from app.domain.entities.huesped import CargoHuesped, Huesped
from app.domain.exceptions.cargo_huesped import (
    EstadoCuentaCerradoError,
    HuespedDelGuiaNoEncontradoError,
)
from app.domain.interfaces.huesped import HuespedRepository


class InMemoryHuespedRepository(HuespedRepository):
    def __init__(self) -> None:
        self._huespedes: dict[int, Huesped] = {}
        self._cargos: dict[int, CargoHuesped] = {}
        self._lock = Lock()

    def obtener(self, id_huesped: int) -> Huesped | None:
        with self._lock:
            return self._huespedes.get(id_huesped)

    def registrar_cargo(self, cargo: CargoHuesped) -> tuple[CargoHuesped, int]:
        with self._lock:
            # Revisar y guardar bajo el mismo lock: un cierre simultáneo no
            # deja colar un cargo sobre una cuenta cerrada.
            huesped = self._huespedes.get(cargo.id_huesped)
            if huesped is None:
                raise HuespedDelGuiaNoEncontradoError()
            if not huesped.cuenta_abierta:
                raise EstadoCuentaCerradoError()
            registrado = replace(cargo, id_cargo=max(self._cargos, default=0) + 1)
            self._cargos[registrado.id_cargo] = registrado
            return registrado, self._total(cargo.id_huesped)

    def listar_cargos(self, id_huesped: int) -> list[CargoHuesped]:
        with self._lock:
            return [c for c in self._cargos.values() if c.id_huesped == id_huesped]

    def crear_si_no_existe(self, huesped: Huesped, cargos: Iterable[CargoHuesped] = ()) -> None:
        with self._lock:
            if huesped.id_huesped in self._huespedes:
                return
            self._huespedes[huesped.id_huesped] = huesped
            for cargo in cargos:
                self._cargos.setdefault(cargo.id_cargo, cargo)

    def _total(self, id_huesped: int) -> int:
        return sum(c.monto for c in self._cargos.values() if c.id_huesped == id_huesped)
