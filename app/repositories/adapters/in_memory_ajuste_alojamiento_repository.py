from dataclasses import replace
from threading import Lock

from app.domain.entities.ajuste_alojamiento import AjusteAlojamiento
from app.domain.interfaces.ajuste_alojamiento import AjusteAlojamientoRepository


class InMemoryAjusteAlojamientoRepository(AjusteAlojamientoRepository):
    def __init__(self) -> None:
        self._ajustes: dict[int, AjusteAlojamiento] = {}
        self._siguiente_id = 1
        self._lock = Lock()

    def registrar(self, ajuste: AjusteAlojamiento) -> AjusteAlojamiento:
        with self._lock:
            registrado = replace(ajuste, id_ajuste=self._siguiente_id)
            self._ajustes[registrado.id_ajuste] = registrado
            self._siguiente_id += 1
            return registrado

    def listar_por_paquete(self, id_paquete: int) -> list[AjusteAlojamiento]:
        with self._lock:
            return [a for a in self._ajustes.values() if a.id_paquete == id_paquete]
