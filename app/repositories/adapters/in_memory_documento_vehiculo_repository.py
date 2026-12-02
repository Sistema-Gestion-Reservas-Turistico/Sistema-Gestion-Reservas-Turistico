from dataclasses import replace
from datetime import date
from threading import Lock

from app.domain.entities.documento_vehiculo import ESTADO_DOCUMENTO_VIGENTE, DocumentoVehiculo
from app.domain.exceptions.documento_vehiculo import DocumentoVigenteDuplicadoError
from app.domain.interfaces.documento_vehiculo import DocumentoVehiculoRepository


class InMemoryDocumentoVehiculoRepository(DocumentoVehiculoRepository):
    def __init__(self) -> None:
        self._documentos: dict[int, DocumentoVehiculo] = {}
        self._siguiente_id = 1
        self._lock = Lock()

    def registrar(self, documento: DocumentoVehiculo, hoy: date, dias_alerta: int) -> DocumentoVehiculo:
        with self._lock:
            # Revisar y guardar bajo el mismo lock evita dos vigentes por
            # solicitudes simultáneas.
            if any(
                d.id_vehiculo == documento.id_vehiculo
                and d.tipo_documento == documento.tipo_documento
                and d.estado_en(hoy, dias_alerta) == ESTADO_DOCUMENTO_VIGENTE
                for d in self._documentos.values()
            ):
                raise DocumentoVigenteDuplicadoError()
            registrado = replace(documento, id_documento=self._siguiente_id)
            self._documentos[registrado.id_documento] = registrado
            self._siguiente_id += 1
            return registrado

    def listar_por_vehiculo(self, id_vehiculo: int) -> list[DocumentoVehiculo]:
        with self._lock:
            return [d for d in self._documentos.values() if d.id_vehiculo == id_vehiculo]

    def listar(self) -> list[DocumentoVehiculo]:
        with self._lock:
            return list(self._documentos.values())

    def marcar_alerta_enviada(self, id_documento: int) -> None:
        with self._lock:
            documento = self._documentos.get(id_documento)
            if documento is not None:
                self._documentos[id_documento] = replace(documento, alerta_enviada=True)
