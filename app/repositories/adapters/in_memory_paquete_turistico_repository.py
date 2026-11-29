from dataclasses import replace
from decimal import Decimal
from threading import Lock

from app.domain.entities.paquete_turistico import (
    ESTADO_BORRADOR,
    ESTADO_PUBLICADO,
    PaqueteTuristico,
)
from app.domain.exceptions.paquete_turistico import (
    PaqueteDuplicadoError,
    PaqueteNoEncontradoError,
)
from app.domain.exceptions.publicacion_paquete import PaqueteYaPublicadoError
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository


class InMemoryPaqueteTuristicoRepository(PaqueteTuristicoRepository):
    def __init__(self) -> None:
        self._paquetes: dict[int, PaqueteTuristico] = {}
        self._siguiente_id = 1
        self._lock = Lock()

    def crear(self, paquete: PaqueteTuristico) -> PaqueteTuristico:
        with self._lock:
            # Verificar y guardar bajo el mismo lock evita que dos solicitudes
            # simultáneas creen el mismo paquete (como un índice único en BD).
            if any(
                existente.tiene_mismo_nombre_y_fechas(paquete)
                for existente in self._paquetes.values()
            ):
                raise PaqueteDuplicadoError()
            while self._siguiente_id in self._paquetes:  # ids de demostración
                self._siguiente_id += 1
            creado = replace(paquete, id_paquete=self._siguiente_id)
            self._paquetes[creado.id_paquete] = creado
            self._siguiente_id += 1
            return creado

    def obtener_por_id(self, id_paquete: int) -> PaqueteTuristico | None:
        with self._lock:
            return self._paquetes.get(id_paquete)

    def publicar(self, id_paquete: int, precio: Decimal) -> PaqueteTuristico:
        with self._lock:
            paquete = self._paquetes.get(id_paquete)
            if paquete is None:
                raise PaqueteNoEncontradoError()
            if paquete.estado != ESTADO_BORRADOR:
                raise PaqueteYaPublicadoError()
            publicado = replace(paquete, estado=ESTADO_PUBLICADO, precio=precio)
            self._paquetes[id_paquete] = publicado
            return publicado

    def listar(self) -> list[PaqueteTuristico]:
        with self._lock:
            return list(self._paquetes.values())

    def crear_si_no_existe(self, paquete: PaqueteTuristico) -> PaqueteTuristico:
        with self._lock:
            return self._paquetes.setdefault(paquete.id_paquete, paquete)
