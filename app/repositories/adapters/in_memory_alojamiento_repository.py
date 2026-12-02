from dataclasses import replace
from threading import Lock

from app.domain.entities.alojamiento import Alojamiento
from app.domain.exceptions.alojamiento import (
    AlojamientoDuplicadoError,
    AlojamientoNoEncontradoError,
)
from app.domain.interfaces.alojamiento import AlojamientoRepository


class InMemoryAlojamientoRepository(AlojamientoRepository):
    def __init__(self) -> None:
        self._alojamientos: dict[int, Alojamiento] = {}
        self._siguiente_id = 1
        self._lock = Lock()

    def crear(self, alojamiento: Alojamiento) -> Alojamiento:
        with self._lock:
            # Verificar y guardar bajo el mismo lock evita duplicados por
            # solicitudes simultáneas (como un índice único en BD).
            self._verificar_unico(alojamiento)
            # Se saltan los ids ocupados por alojamientos de demostración (27, 28).
            while self._siguiente_id in self._alojamientos:
                self._siguiente_id += 1
            creado = replace(alojamiento, id_alojamiento=self._siguiente_id)
            self._alojamientos[creado.id_alojamiento] = creado
            self._siguiente_id += 1
            return creado

    def listar_activos(self) -> list[Alojamiento]:
        with self._lock:
            return [a for a in self._alojamientos.values() if a.visible_en_catalogo]

    def crear_si_no_existe(self, alojamiento: Alojamiento) -> Alojamiento:
        with self._lock:
            return self._alojamientos.setdefault(alojamiento.id_alojamiento, alojamiento)

    def actualizar(self, alojamiento: Alojamiento) -> Alojamiento:
        with self._lock:
            if alojamiento.id_alojamiento not in self._alojamientos:
                raise AlojamientoNoEncontradoError()
            self._verificar_unico(alojamiento)
            self._alojamientos[alojamiento.id_alojamiento] = alojamiento
            return alojamiento

    def obtener_por_id(self, id_alojamiento: int) -> Alojamiento | None:
        with self._lock:
            return self._alojamientos.get(id_alojamiento)

    def _verificar_unico(self, alojamiento: Alojamiento) -> None:
        if any(
            existente.id_alojamiento != alojamiento.id_alojamiento
            and existente.tiene_mismo_nombre_y_municipio(alojamiento)
            for existente in self._alojamientos.values()
        ):
            raise AlojamientoDuplicadoError()
