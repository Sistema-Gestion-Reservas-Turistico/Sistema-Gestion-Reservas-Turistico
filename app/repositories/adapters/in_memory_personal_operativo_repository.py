from dataclasses import replace
from threading import Lock

from app.domain.entities.personal_operativo import PersonalOperativo
from app.domain.exceptions.personal_operativo import PersonalNoEncontradoError
from app.domain.interfaces.personal_operativo import PersonalOperativoRepository


class InMemoryPersonalOperativoRepository(PersonalOperativoRepository):
    def __init__(self) -> None:
        self._personal: dict[int, PersonalOperativo] = {}
        self._siguiente_id = 1
        self._lock = Lock()

    def registrar(self, personal: PersonalOperativo) -> PersonalOperativo:
        with self._lock:
            registrado = replace(personal, id_personal=self._siguiente_id)
            self._personal[registrado.id_personal] = registrado
            self._siguiente_id += 1
            return registrado

    def obtener(self, id_personal: int) -> PersonalOperativo | None:
        with self._lock:
            return self._personal.get(id_personal)

    def obtener_por_usuario(self, id_usuario: int) -> PersonalOperativo | None:
        with self._lock:
            return next((p for p in self._personal.values() if p.id_usuario == id_usuario), None)

    def actualizar_estado(self, id_personal: int, estado: str) -> PersonalOperativo:
        with self._lock:
            personal = self._personal.get(id_personal)
            if personal is None:
                raise PersonalNoEncontradoError()
            actualizado = replace(personal, estado=estado)
            self._personal[id_personal] = actualizado
            return actualizado
