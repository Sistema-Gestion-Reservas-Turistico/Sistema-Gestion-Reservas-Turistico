"""HU-24 (a): el conductor registra el SOAT, la revisión técnico-mecánica o el
seguro de su vehículo; el estado se calcula con la fecha de vencimiento."""

import re
from collections.abc import Callable
from datetime import date
from urllib.parse import urlparse

from app.domain.entities.documento_vehiculo import (
    TIPOS_DOCUMENTO_VEHICULO,
    DocumentoVehiculo,
)
from app.domain.exceptions.documento_vehiculo import (
    DatosDocumentoInvalidosError,
    DocumentoVigenteDuplicadoError,
    PersistenciaDocumentoError,
    VehiculoDelConductorNoEncontradoError,
)
from app.domain.interfaces.documento_vehiculo import DocumentoVehiculoRepository
from app.domain.interfaces.ruta_transporte import VehiculoRepository
from app.domain.models.documento_vehiculo import (
    MENSAJE_DOCUMENTO_REGISTRADO,
    DocumentoVehiculoData,
    DocumentoVehiculoResponse,
    RegistrarDocumentoCreate,
)
from app.services.use_cases.consultar_avisos_destino import hoy_en_colombia


_FORMATO_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class RegistrarDocumentoVehiculoUseCase:
    def __init__(
        self,
        vehiculos: VehiculoRepository,
        documentos: DocumentoVehiculoRepository,
        dias_alerta: int,
        hoy: Callable[[], date] = hoy_en_colombia,
    ) -> None:
        self._vehiculos = vehiculos
        self._documentos = documentos
        self._dias_alerta = dias_alerta
        self._hoy = hoy

    def ejecutar(
        self, id_vehiculo: int | str, id_conductor: int, datos: RegistrarDocumentoCreate
    ) -> DocumentoVehiculoResponse:
        hoy = self._hoy()
        # 1. Formato y fechas (400).
        id_vehiculo = _validar_id_vehiculo(id_vehiculo)
        tipo = _validar_tipo(datos.tipo_documento)
        numero = _texto_obligatorio(datos.numero_documento, "Debe indicar el número del documento")
        vencimiento = _fecha(datos.fecha_vencimiento, "fecha_vencimiento", obligatoria=True)
        expedicion = _fecha(datos.fecha_expedicion, "fecha_expedicion", obligatoria=False)
        if vencimiento < hoy:
            raise DatosDocumentoInvalidosError("La fecha de vencimiento no puede ser anterior a la fecha actual")
        if expedicion is not None and vencimiento < expedicion:
            raise DatosDocumentoInvalidosError(
                "La fecha de vencimiento no puede ser anterior a la fecha de expedición"
            )
        archivo = _validar_archivo(datos.archivo_url)

        try:
            # 2. Vehículo del conductor (404).
            vehiculo = self._vehiculos.obtener_por_id(id_vehiculo)
            if vehiculo is None or not vehiculo.pertenece_a(id_conductor):
                raise VehiculoDelConductorNoEncontradoError()

            # 3. Registro: un solo documento VIGENTE por tipo (409).
            documento = self._documentos.registrar(
                DocumentoVehiculo(
                    id_documento=0,
                    id_vehiculo=id_vehiculo,
                    tipo_documento=tipo,
                    numero_documento=numero,
                    fecha_vencimiento=vencimiento,
                    fecha_expedicion=expedicion,
                    archivo_url=archivo,
                ),
                hoy,
                self._dias_alerta,
            )
        except (VehiculoDelConductorNoEncontradoError, DocumentoVigenteDuplicadoError):
            raise
        except Exception as error:
            raise PersistenciaDocumentoError() from error

        return DocumentoVehiculoResponse(
            mensaje=MENSAJE_DOCUMENTO_REGISTRADO,
            data=DocumentoVehiculoData(
                id_documento=documento.id_documento,
                id_vehiculo=documento.id_vehiculo,
                tipo_documento=documento.tipo_documento,
                numero_documento=documento.numero_documento,
                fecha_vencimiento=documento.fecha_vencimiento.isoformat(),
                estado_documento=documento.estado_en(hoy, self._dias_alerta),
                dias_para_vencer=documento.dias_para_vencer(hoy),
            ),
        )


def _validar_id_vehiculo(id_vehiculo: int | str) -> int:
    if isinstance(id_vehiculo, str):
        texto = id_vehiculo.strip()
        id_vehiculo = int(texto) if texto.isascii() and texto.isdigit() else 0
    if isinstance(id_vehiculo, bool) or not isinstance(id_vehiculo, int) or id_vehiculo <= 0:
        raise DatosDocumentoInvalidosError("El identificador del vehículo no es válido")
    return id_vehiculo


def _validar_tipo(tipo: str | None) -> str:
    codigo = tipo.strip().upper() if isinstance(tipo, str) else ""
    if codigo not in TIPOS_DOCUMENTO_VEHICULO:
        raise DatosDocumentoInvalidosError(
            "El tipo de documento debe ser SOAT, REVISION_TECNICOMECANICA o SEGURO"
        )
    return codigo


def _texto_obligatorio(valor: str | None, mensaje: str) -> str:
    texto = " ".join(valor.split()) if isinstance(valor, str) else ""
    if not texto:
        raise DatosDocumentoInvalidosError(mensaje)
    return texto


def _fecha(valor: str | None, campo: str, obligatoria: bool) -> date | None:
    if valor is None or not str(valor).strip():
        if obligatoria:
            raise DatosDocumentoInvalidosError("Debe indicar la fecha de vencimiento")
        return None
    texto = valor.strip()
    try:
        if not _FORMATO_FECHA.match(texto):
            raise ValueError(texto)
        return date.fromisoformat(texto)
    except ValueError as error:
        raise DatosDocumentoInvalidosError(f"La {campo} debe tener el formato YYYY-MM-DD") from error


def _validar_archivo(url: str | None) -> str | None:
    if url is None or not url.strip():
        return None
    texto = url.strip()
    partes = urlparse(texto)
    if partes.scheme not in ("http", "https") or not partes.netloc or " " in texto:
        raise DatosDocumentoInvalidosError("El archivo_url debe ser una URL http o https válida")
    return texto
