from dataclasses import replace
from threading import Lock

from app.domain.entities.destino import AvisoDestino, Destino
from app.domain.exceptions.destino import DestinoNoEncontradoError
from app.domain.exceptions.gestion_destino import DestinoDuplicadoError
from app.domain.interfaces.destino import DestinoRepository


class InMemoryDestinoRepository(DestinoRepository):
    def __init__(self) -> None:
        self._destinos: dict[int, Destino] = {}
        self._lock = Lock()

    def obtener_por_id(self, id_destino: int) -> Destino | None:
        with self._lock:
            return self._destinos.get(id_destino)

    def actualizar_coordenadas(
        self,
        id_destino: int,
        latitud: float,
        longitud: float,
    ) -> Destino:
        with self._lock:
            destino = self._destinos.get(id_destino)
            if destino is None:
                raise DestinoNoEncontradoError()
            actualizado = replace(
                destino,
                latitud=latitud,
                longitud=longitud,
                estado_coordenadas="REGISTRADAS",
            )
            self._destinos[id_destino] = actualizado
            return actualizado

    def crear_si_no_existe(self, destino: Destino) -> Destino:
        with self._lock:
            existente = self._destinos.get(destino.id_destino)
            if existente is not None:
                return existente
            self._destinos[destino.id_destino] = destino
            return destino

    def listar_activos(self) -> list[Destino]:
        with self._lock:
            return [destino for destino in self._destinos.values() if destino.activo]

    def listar_activos_con_coordenadas(self) -> list[Destino]:
        with self._lock:
            return [
                destino
                for destino in self._destinos.values()
                if destino.activo
                and destino.latitud is not None
                and destino.longitud is not None
            ]

    def crear(self, destino: Destino) -> Destino:
        with self._lock:
            # Verificar y guardar bajo el mismo lock evita duplicados por
            # solicitudes simultáneas (como un índice único en BD).
            self._verificar_unico(destino)
            # max + 1: no pisa los destinos sembrados con id fijo (15, 16, 20).
            id_destino = max(self._destinos, default=0) + 1
            creado = replace(
                destino,
                id_destino=id_destino,
                avisos=self._numerar_avisos(destino.avisos),
            )
            self._destinos[id_destino] = creado
            return creado

    def actualizar(self, destino: Destino) -> Destino:
        with self._lock:
            if destino.id_destino not in self._destinos:
                raise DestinoNoEncontradoError()
            self._verificar_unico(destino)
            actualizado = replace(destino, avisos=self._numerar_avisos(destino.avisos))
            self._destinos[destino.id_destino] = actualizado
            return actualizado

    def _verificar_unico(self, destino: Destino) -> None:
        if any(
            existente.id_destino != destino.id_destino
            and existente.tiene_mismo_nombre_y_municipio(destino)
            for existente in self._destinos.values()
        ):
            raise DestinoDuplicadoError()

    def _numerar_avisos(
        self, avisos: tuple[AvisoDestino, ...]
    ) -> tuple[AvisoDestino, ...]:
        """Da a cada aviso sin id (0) un id único entre todos los destinos."""
        siguiente = 1 + max(
            (aviso.id_aviso for d in self._destinos.values() for aviso in d.avisos),
            default=0,
        )
        numerados = []
        for aviso in avisos:
            if aviso.id_aviso == 0:
                aviso = replace(aviso, id_aviso=siguiente)
                siguiente += 1
            numerados.append(aviso)
        return tuple(numerados)
