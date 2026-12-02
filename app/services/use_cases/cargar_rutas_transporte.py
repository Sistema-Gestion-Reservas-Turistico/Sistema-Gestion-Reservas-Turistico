"""Datos de demostración para HU-26 mientras no exista la asignación (HU-25).

Las rutas se crean sin destino (id_destino=None) para no ocupar nombres que
el administrador registra con NEW-03 (p. ej. "Armenia - Salento" en el 15).

Crea dos conductores que pueden iniciar sesión, un vehículo para cada uno y
una ruta asignada a cada vehículo. También crea un guía (HU-27) y la ruta 50
sin paradas (Caso 2 de HU-27; NEW-03 no permite crear rutas sin paradas).
Es idempotente.
"""

from datetime import datetime, timedelta, timezone

from app.domain.entities.ruta_transporte import ParadaRuta, RutaTransporte, Vehiculo
from app.domain.entities.usuario import Usuario
from app.domain.interfaces.ruta_transporte import (
    RutaTransporteRepository,
    VehiculoRepository,
)
from app.domain.interfaces.usuarios import UsuarioRepository
from app.services.security.passwords import hash_password


ROL_CONDUCTOR = "Conductor"
CORREO_CONDUCTOR_DEMO = "conductor.demo@correo.com"
CORREO_CONDUCTOR_OTRO = "conductor.otro@correo.com"
CORREO_GUIA_DEMO = "guia.demo@correo.com"
ROL_GUIA = "Guía"
_PASSWORD_DEMO = "Viaje2026"
_ZONA_HORARIA = timezone(timedelta(hours=-5), name="COT")

_TERMINAL_ARMENIA = ParadaRuta(
    1,
    "Terminal de Armenia",
    4.5339,
    -75.6811,
    tipo_parada="ORIGEN",
    hora_programada="07:00",
    es_punto_abordaje=True,
)


class CargarRutasTransporte:
    def __init__(
        self,
        usuarios: UsuarioRepository,
        vehiculos: VehiculoRepository,
        rutas: RutaTransporteRepository,
    ) -> None:
        self._usuarios = usuarios
        self._vehiculos = vehiculos
        self._rutas = rutas

    def ejecutar(self) -> None:
        conductor_demo = self._conductor(CORREO_CONDUCTOR_DEMO, "PRUEBA101", "Demo")
        conductor_otro = self._conductor(CORREO_CONDUCTOR_OTRO, "PRUEBA102", "Otro")
        # Después de los conductores, para no cambiar sus ids (3 y 4).
        self._usuario(CORREO_GUIA_DEMO, "PRUEBA201", "Guía", "Demo", ROL_GUIA)

        self._vehiculos.crear_si_no_existe(
            Vehiculo(
                id_vehiculo=1,
                placa="TUR123",
                id_conductor=conductor_demo.id,
                marca="Mercedes-Benz",
                modelo_anio=2022,
                capacidad=19,
                tipo_vehiculo="MINIBUS",
            )
        )
        self._vehiculos.crear_si_no_existe(
            Vehiculo(
                id_vehiculo=2,
                placa="TUR456",
                id_conductor=conductor_otro.id,
                marca="Toyota",
                modelo_anio=2021,
                capacidad=7,
                tipo_vehiculo="CAMIONETA",
            )
        )

        self._rutas.crear_si_no_existe(
            RutaTransporte(
                id_ruta=44,
                nombre="Armenia - Salento",
                id_vehiculo=1,
                paradas=(
                    # La parada sin coordenadas no se dibuja en el mapa.
                    ParadaRuta(
                        3, "Parque principal de Salento", tipo_parada="DESTINO", hora_programada="08:30"
                    ),
                    ParadaRuta(
                        2,
                        "Reserva Natural Demo",
                        4.6372,
                        -75.5712,
                        tipo_parada="ATRACTIVO",
                        hora_programada="07:45",
                    ),
                    _TERMINAL_ARMENIA,
                ),
            )
        )
        self._rutas.crear_si_no_existe(
            RutaTransporte(
                id_ruta=45,
                nombre="Armenia - Filandia",
                id_vehiculo=2,
                paradas=(
                    _TERMINAL_ARMENIA,
                    ParadaRuta(
                        2,
                        "Parque principal de Filandia",
                        4.6747,
                        -75.6583,
                        tipo_parada="DESTINO",
                        hora_programada="07:50",
                    ),
                ),
            )
        )

        self._rutas.crear_si_no_existe(
            RutaTransporte(id_ruta=50, nombre="Ruta en diseño Demo", id_vehiculo=None, paradas=())
        )

    def _conductor(self, correo: str, documento: str, apellido: str) -> Usuario:
        return self._usuario(correo, documento, "Conductor", apellido, ROL_CONDUCTOR)

    def _usuario(
        self, correo: str, documento: str, nombres: str, apellidos: str, rol: str
    ) -> Usuario:
        existente = self._usuarios.buscar_por_correo(correo)
        if existente is not None:
            return existente
        ahora = datetime.now(_ZONA_HORARIA)
        return self._usuarios.registrar(
            Usuario(
                id=0,
                tipo_documento="CC",
                numero_documento=documento,
                nombres=nombres,
                apellidos=apellidos,
                correo=correo,
                telefono=None,
                password_hash=hash_password(_PASSWORD_DEMO),
                rol=rol,
                estado="ACTIVO",
                acepta_tratamiento_datos=True,
                fecha_aceptacion_datos=ahora,
                intentos_fallidos=0,
                bloqueado_hasta=None,
                creado_en=ahora,
            )
        )
