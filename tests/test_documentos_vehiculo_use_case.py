from dataclasses import replace
from datetime import date, datetime

import pytest

from app.domain.entities.documento_vehiculo import DocumentoVehiculo
from app.domain.entities.ruta_transporte import Vehiculo
from app.domain.entities.usuario import Usuario
from app.domain.exceptions.documento_vehiculo import (
    DatosDocumentoInvalidosError,
    DocumentoVigenteDuplicadoError,
    PersistenciaDocumentoError,
    VehiculoDelConductorNoEncontradoError,
)
from app.domain.models.documento_vehiculo import RegistrarDocumentoCreate
from app.repositories.adapters.disponibilidad_vehiculo_interna import DisponibilidadVehiculoInterna
from app.repositories.adapters.in_memory_documento_vehiculo_repository import (
    InMemoryDocumentoVehiculoRepository,
)
from app.repositories.adapters.in_memory_notificacion_correo_service import (
    InMemoryNotificacionCorreoService,
)
from app.repositories.adapters.in_memory_ruta_transporte_repository import InMemoryVehiculoRepository
from app.repositories.adapters.in_memory_usuario_repository import InMemoryUsuarioRepository
from app.repositories.adapters.in_memory_vinculo_transporte_repository import (
    InMemoryVinculoTransporteRepository,
)
from app.services.use_cases.enviar_alertas_vencimiento import EnviarAlertasVencimientoUseCase
from app.services.use_cases.registrar_documento_vehiculo import RegistrarDocumentoVehiculoUseCase


HOY = date(2026, 10, 25)  # la fecha del ejemplo de la historia
CONDUCTOR = 7
SOAT = RegistrarDocumentoCreate("SOAT", "SOAT-2026-4471", None, "2027-03-15")


@pytest.fixture
def vehiculos() -> InMemoryVehiculoRepository:
    repo = InMemoryVehiculoRepository()
    repo.crear_si_no_existe(Vehiculo(18, "ABC123", id_conductor=CONDUCTOR, capacidad=35))
    repo.crear_si_no_existe(Vehiculo(20, "OTR001", id_conductor=8, capacidad=30))
    return repo


@pytest.fixture
def documentos() -> InMemoryDocumentoVehiculoRepository:
    return InMemoryDocumentoVehiculoRepository()


def caso_en(vehiculos, documentos, hoy=HOY) -> RegistrarDocumentoVehiculoUseCase:
    return RegistrarDocumentoVehiculoUseCase(vehiculos, documentos, 30, hoy=lambda: hoy)


@pytest.fixture
def caso(vehiculos, documentos) -> RegistrarDocumentoVehiculoUseCase:
    return caso_en(vehiculos, documentos)


# ── Registro, dias_para_vencer y estado ─────────────────────────────────


def test_registra_soat_vigente(caso, documentos) -> None:
    respuesta = caso.ejecutar("18", CONDUCTOR, SOAT)

    assert respuesta.mensaje == "Documento del vehículo registrado exitosamente"
    d = respuesta.data
    assert (d.id_documento, d.id_vehiculo, d.tipo_documento, d.numero_documento) == (1, 18, "SOAT", "SOAT-2026-4471")
    assert (d.fecha_vencimiento, d.estado_documento, d.dias_para_vencer) == ("2027-03-15", "VIGENTE", 141)
    assert documentos.listar_por_vehiculo(18)[0].tipo_documento == "SOAT"


@pytest.mark.parametrize(
    ("vencimiento", "estado", "dias"),
    [("2026-10-25", "POR_VENCER", 0), ("2026-11-24", "POR_VENCER", 30), ("2026-11-25", "VIGENTE", 31)],
)
def test_estado_segun_los_dias_para_vencer(caso, vencimiento, estado, dias) -> None:
    d = caso.ejecutar(18, CONDUCTOR, replace(SOAT, fecha_vencimiento=vencimiento)).data
    assert (d.estado_documento, d.dias_para_vencer) == (estado, dias)


def test_estado_vencido_cuando_pasa_la_fecha() -> None:
    documento = DocumentoVehiculo(1, 18, "SOAT", "X", date(2026, 10, 24))
    assert documento.estado_en(HOY, 30) == "VENCIDO"
    assert documento.dias_para_vencer(HOY) == -1


def test_normaliza_tipo_y_guarda_expedicion_y_soporte(caso, documentos) -> None:
    caso.ejecutar(18, CONDUCTOR, RegistrarDocumentoCreate(
        " seguro ", " POL-99 ", "2026-01-10", "2027-01-10", "https://almacenamiento.ejemplo.com/poliza.pdf",
    ))
    guardado = documentos.listar_por_vehiculo(18)[0]
    assert (guardado.tipo_documento, guardado.numero_documento, guardado.fecha_expedicion) == ("SEGURO", "POL-99", date(2026, 1, 10))
    assert guardado.archivo_url == "https://almacenamiento.ejemplo.com/poliza.pdf"


# ── Un documento VIGENTE por tipo ───────────────────────────────────────


def test_documento_vigente_duplicado(caso) -> None:
    caso.ejecutar(18, CONDUCTOR, SOAT)
    with pytest.raises(
        DocumentoVigenteDuplicadoError,
        match="^Ya existe un documento vigente de este tipo para el vehículo$",
    ):
        caso.ejecutar(18, CONDUCTOR, replace(SOAT, fecha_vencimiento="2027-06-01"))


def test_renovacion_permitida_si_el_actual_esta_por_vencer(caso) -> None:
    caso.ejecutar(18, CONDUCTOR, replace(SOAT, fecha_vencimiento="2026-11-10"))  # POR_VENCER
    assert caso.ejecutar(18, CONDUCTOR, SOAT).data.estado_documento == "VIGENTE"


def test_otro_tipo_o_vehiculo_no_cuenta_como_duplicado(caso, vehiculos) -> None:
    caso.ejecutar(18, CONDUCTOR, SOAT)
    assert caso.ejecutar(18, CONDUCTOR, replace(SOAT, tipo_documento="SEGURO")).success
    vehiculos.crear_si_no_existe(Vehiculo(19, "DOS002", id_conductor=CONDUCTOR, capacidad=10))
    assert caso.ejecutar(19, CONDUCTOR, SOAT).success


# ── Fechas y datos inválidos ────────────────────────────────────────────


@pytest.mark.parametrize(
    ("datos", "mensaje"),
    [
        (replace(SOAT, fecha_vencimiento="2025-01-01"), "La fecha de vencimiento no puede ser anterior a la fecha actual"),
        (replace(SOAT, fecha_vencimiento="2026-10-24"), "La fecha de vencimiento no puede ser anterior a la fecha actual"),
        (replace(SOAT, fecha_expedicion="2027-04-01"), "La fecha de vencimiento no puede ser anterior a la fecha de expedición"),
        (replace(SOAT, tipo_documento="LICENCIA"), "El tipo de documento debe ser SOAT, REVISION_TECNICOMECANICA o SEGURO"),
        (replace(SOAT, tipo_documento=None), "El tipo de documento debe ser SOAT, REVISION_TECNICOMECANICA o SEGURO"),
        (replace(SOAT, numero_documento="  "), "Debe indicar el número del documento"),
        (replace(SOAT, fecha_vencimiento=None), "Debe indicar la fecha de vencimiento"),
        (replace(SOAT, fecha_vencimiento="15/03/2027"), "La fecha_vencimiento debe tener el formato YYYY-MM-DD"),
        (replace(SOAT, fecha_expedicion="2026-02-30"), "La fecha_expedicion debe tener el formato YYYY-MM-DD"),
        (replace(SOAT, archivo_url="ftp://x/y.pdf"), "El archivo_url debe ser una URL http o https válida"),
    ],
)
def test_datos_invalidos(caso, datos, mensaje) -> None:
    with pytest.raises(DatosDocumentoInvalidosError, match=f"^{mensaje}$"):
        caso.ejecutar(18, CONDUCTOR, datos)


@pytest.mark.parametrize("id_vehiculo", ["abc", "0", True])
def test_identificador_invalido(caso, id_vehiculo) -> None:
    with pytest.raises(DatosDocumentoInvalidosError, match="^El identificador del vehículo no es válido$"):
        caso.ejecutar(id_vehiculo, CONDUCTOR, SOAT)


@pytest.mark.parametrize("id_vehiculo", [20, 9999])  # de otro conductor; inexistente
def test_vehiculo_ajeno_o_inexistente(caso, id_vehiculo) -> None:
    with pytest.raises(VehiculoDelConductorNoEncontradoError):
        caso.ejecutar(id_vehiculo, CONDUCTOR, SOAT)


@pytest.mark.parametrize(("repositorio", "metodo"), [("vehiculos", "obtener_por_id"), ("documentos", "registrar")])
def test_falla_de_base_de_datos(vehiculos, documentos, repositorio, metodo) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    setattr({"vehiculos": vehiculos, "documentos": documentos}[repositorio], metodo, caer)

    with pytest.raises(PersistenciaDocumentoError, match="^No fue posible registrar el documento del vehículo$"):
        caso_en(vehiculos, documentos).ejecutar(18, CONDUCTOR, SOAT)


# ── Disponibilidad: documento obligatorio vencido ───────────────────────


def dispo(vehiculos, documentos, hoy):
    return DisponibilidadVehiculoInterna(InMemoryVinculoTransporteRepository(), vehiculos, documentos, lambda: hoy)


FECHAS_VIAJE = (date(2027, 2, 5), date(2027, 2, 8))


def test_vehiculo_sin_documentos_sigue_disponible(vehiculos, documentos) -> None:
    assert dispo(vehiculos, documentos, HOY).esta_disponible(18, *FECHAS_VIAJE) is True


@pytest.mark.parametrize("tipo", ["SOAT", "REVISION_TECNICOMECANICA"])
def test_obligatorio_vencido_no_esta_disponible(vehiculos, documentos, tipo) -> None:
    caso_en(vehiculos, documentos).ejecutar(18, CONDUCTOR, replace(SOAT, tipo_documento=tipo, fecha_vencimiento="2026-11-30"))
    assert dispo(vehiculos, documentos, date(2026, 11, 30)).esta_disponible(18, *FECHAS_VIAJE) is True
    assert dispo(vehiculos, documentos, date(2026, 12, 1)).esta_disponible(18, *FECHAS_VIAJE) is False


def test_seguro_vencido_no_bloquea(vehiculos, documentos) -> None:
    caso_en(vehiculos, documentos).ejecutar(18, CONDUCTOR, replace(SOAT, tipo_documento="SEGURO", fecha_vencimiento="2026-11-30"))
    assert dispo(vehiculos, documentos, date(2027, 1, 1)).esta_disponible(18, *FECHAS_VIAJE) is True


def test_obligatorio_renovado_vuelve_a_estar_disponible(vehiculos, documentos) -> None:
    caso_en(vehiculos, documentos).ejecutar(18, CONDUCTOR, replace(SOAT, fecha_vencimiento="2026-11-30"))
    caso_en(vehiculos, documentos, hoy=date(2026, 12, 5)).ejecutar(18, CONDUCTOR, replace(SOAT, fecha_vencimiento="2027-12-05"))
    assert dispo(vehiculos, documentos, date(2026, 12, 5)).esta_disponible(18, *FECHAS_VIAJE) is True


# ── Tarea programada de alertas a 30 días ───────────────────────────────


@pytest.fixture
def usuarios() -> InMemoryUsuarioRepository:
    repo = InMemoryUsuarioRepository()
    ahora = datetime(2026, 1, 1)
    for i in range(1, 8):  # el séptimo (id 7) es el conductor del vehículo 18
        repo.registrar(Usuario(0, "CC", f"D{i}", "Carlos", "Rojas", f"u{i}@correo.com", None, "x",
                               "Conductor", "ACTIVO", True, ahora, 0, None, ahora))
    return repo


def alertas(documentos, vehiculos, usuarios, correo, hoy):
    return EnviarAlertasVencimientoUseCase(documentos, vehiculos, usuarios, correo, 30, hoy=lambda: hoy)


def test_alerta_a_30_dias_una_sola_vez(vehiculos, documentos, usuarios) -> None:
    correo = InMemoryNotificacionCorreoService()
    caso_en(vehiculos, documentos).ejecutar(18, CONDUCTOR, replace(SOAT, fecha_vencimiento="2026-12-31"))

    assert alertas(documentos, vehiculos, usuarios, correo, date(2026, 11, 30)).ejecutar().enviadas == 0  # faltan 31
    resultado = alertas(documentos, vehiculos, usuarios, correo, date(2026, 12, 1)).ejecutar()  # faltan 30
    assert (resultado.enviadas, resultado.fallidas) == (1, 0)
    enviado = correo.correos_enviados[0]
    assert (enviado.destinatario, enviado.asunto) == ("u7@correo.com", "Tu SOAT vence pronto")
    assert "ABC123" in enviado.cuerpo and "31/12/2026" in enviado.cuerpo and "30 días" in enviado.cuerpo
    assert alertas(documentos, vehiculos, usuarios, correo, date(2026, 12, 2)).ejecutar().enviadas == 0


def test_no_alerta_documentos_vencidos(vehiculos, documentos, usuarios) -> None:
    correo = InMemoryNotificacionCorreoService()
    caso_en(vehiculos, documentos).ejecutar(18, CONDUCTOR, replace(SOAT, fecha_vencimiento="2026-11-01"))
    assert alertas(documentos, vehiculos, usuarios, correo, date(2026, 11, 2)).ejecutar().enviadas == 0


def test_si_el_correo_falla_se_reintenta(vehiculos, documentos, usuarios) -> None:
    correo = InMemoryNotificacionCorreoService()
    correo.fallar_envio = True
    caso_en(vehiculos, documentos).ejecutar(18, CONDUCTOR, replace(SOAT, fecha_vencimiento="2026-11-10"))

    assert alertas(documentos, vehiculos, usuarios, correo, HOY).ejecutar().fallidas == 1
    correo.fallar_envio = False
    assert alertas(documentos, vehiculos, usuarios, correo, HOY).ejecutar().enviadas == 1
