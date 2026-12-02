from collections.abc import Iterable
from dataclasses import replace
from datetime import datetime
from threading import Lock

from app.domain.entities.huesped import (
    LIMPIEZA_EN_LIMPIEZA,
    LIMPIEZA_FUERA_DE_SERVICIO,
    OCUPACION_LIBRE,
    OCUPACION_OCUPADA,
    CargoHuesped,
    Habitacion,
    Huesped,
    motivo_destino_no_disponible,
)
from app.domain.exceptions.cargo_huesped import (
    EstadoCuentaCerradoError,
    HuespedDelGuiaNoEncontradoError,
)
from app.domain.exceptions.estado_habitacion import (
    HabitacionNoEncontradaError,
    HabitacionOcupadaFueraDeServicioError,
)
from app.domain.exceptions.traslado_habitacion import (
    HabitacionDestinoNoEncontradaError,
    HabitacionNoDisponibleError,
    HuespedSinHabitacionError,
)
from app.domain.interfaces.huesped import HuespedRepository


class InMemoryHuespedRepository(HuespedRepository):
    def __init__(self) -> None:
        self._huespedes: dict[int, Huesped] = {}
        self._cargos: dict[int, CargoHuesped] = {}
        self._habitaciones: dict[int, Habitacion] = {}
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

    def obtener_habitacion(self, id_habitacion: int) -> Habitacion | None:
        with self._lock:
            return self._habitaciones.get(id_habitacion)

    def trasladar(self, id_huesped: int, id_habitacion_destino: int) -> tuple[Habitacion, Habitacion]:
        with self._lock:
            # Revisar y guardar bajo el mismo lock: dos traslados simultáneos
            # no pueden ocupar la misma habitación.
            huesped = self._huespedes.get(id_huesped)
            if huesped is None:
                raise HuespedDelGuiaNoEncontradoError()
            destino = self._habitaciones.get(id_habitacion_destino)
            if destino is None:
                raise HabitacionDestinoNoEncontradaError()
            origen = self._habitaciones.get(huesped.id_habitacion) if huesped.id_habitacion else None
            if origen is None:
                raise HuespedSinHabitacionError()
            motivo = motivo_destino_no_disponible(huesped, origen, destino)
            if motivo is not None:
                raise HabitacionNoDisponibleError(motivo)

            anterior = replace(origen, ocupacion=OCUPACION_LIBRE, limpieza=LIMPIEZA_EN_LIMPIEZA)
            nueva = replace(destino, ocupacion=OCUPACION_OCUPADA)
            self._habitaciones[anterior.id_habitacion] = anterior
            self._habitaciones[nueva.id_habitacion] = nueva
            self._huespedes[id_huesped] = replace(huesped, id_habitacion=nueva.id_habitacion)
            return anterior, nueva

    def actualizar_limpieza(
        self, id_habitacion: int, estado: str, ahora: datetime
    ) -> tuple[Habitacion, bool]:
        with self._lock:
            # Revisar y guardar bajo el mismo lock: un traslado simultáneo
            # (HU-38) no puede ocupar una habitación que se está retirando.
            habitacion = self._habitaciones.get(id_habitacion)
            if habitacion is None:
                raise HabitacionNoEncontradaError()
            if habitacion.limpieza == estado:
                return habitacion, False
            if estado == LIMPIEZA_FUERA_DE_SERVICIO and habitacion.ocupada:
                raise HabitacionOcupadaFueraDeServicioError()
            actualizada = replace(habitacion, limpieza=estado, fecha_actualizacion=ahora)
            self._habitaciones[id_habitacion] = actualizada
            return actualizada, True

    def habitaciones_con_huespedes(
        self, ids_habitacion: Iterable[int]
    ) -> list[tuple[Habitacion, list[Huesped]]]:
        with self._lock:
            return [
                (
                    self._habitaciones[id_habitacion],
                    [h for h in self._huespedes.values() if h.id_habitacion == id_habitacion],
                )
                for id_habitacion in ids_habitacion
                if id_habitacion in self._habitaciones
            ]

    def crear_habitacion_si_no_existe(self, habitacion: Habitacion) -> None:
        with self._lock:
            self._habitaciones.setdefault(habitacion.id_habitacion, habitacion)

    def listar_por_guia(self, id_guia: int) -> list[Huesped]:
        with self._lock:
            return [h for h in self._huespedes.values() if h.id_guia == id_guia]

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
