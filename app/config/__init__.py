import os
from decimal import Decimal, InvalidOperation


MAX_INTENTOS_FALLIDOS_LOGIN = int(os.getenv("MAX_INTENTOS_FALLIDOS_LOGIN", "5"))
MINUTOS_BLOQUEO_LOGIN = int(os.getenv("MINUTOS_BLOQUEO_LOGIN", "15"))
HORAS_VIGENCIA_TOKEN_ACTIVACION = int(
    os.getenv("HORAS_VIGENCIA_TOKEN_ACTIVACION", "24")
)
MAX_REENVIOS_ACTIVACION_POR_HORA = int(
    os.getenv("MAX_REENVIOS_ACTIVACION_POR_HORA", "3")
)
MINUTOS_INACTIVIDAD_SESION = int(os.getenv("MINUTOS_INACTIVIDAD_SESION", "15"))
JWT_SECRET_KEY = os.getenv(
    "JWT_SECRET_KEY", "local-development-secret-change-before-deploy"
)
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")
# Impuesto sobre el subtotal de los paquetes (IVA). HU-50 / API_INT_CosteoTotal.
try:
    TASA_IMPUESTO_PAQUETES = Decimal(os.getenv("TASA_IMPUESTO_PAQUETES", "0.19"))
except InvalidOperation as error:
    raise ValueError("TASA_IMPUESTO_PAQUETES debe ser un número decimal") from error
# API_GoogleMaps (TEC-05). Sin llave se usa un estimador local de rutas.
GOOGLE_MAPS_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY", "").strip()
SEGUNDOS_TIMEOUT_GOOGLE_MAPS = float(os.getenv("SEGUNDOS_TIMEOUT_GOOGLE_MAPS", "5"))
# HU-24: días de anticipación para POR_VENCER y para la alerta por correo, y
# cada cuántas horas corre la tarea de alertas (TEC-08). Pendiente moverlos a
# parámetros.
DIAS_ALERTA_VENCIMIENTO_DOCUMENTOS = int(os.getenv("DIAS_ALERTA_VENCIMIENTO_DOCUMENTOS", "30"))
HORAS_ENTRE_ALERTAS_DOCUMENTOS = float(os.getenv("HORAS_ENTRE_ALERTAS_DOCUMENTOS", "24"))
# HU-44: cada cuántas horas la tarea programada (TEC-08) actualiza el estado de
# los menús especiales (PROGRAMADO -> VIGENTE -> VENCIDO).
HORAS_ENTRE_ACTUALIZACION_MENUS = float(os.getenv("HORAS_ENTRE_ACTUALIZACION_MENUS", "1"))
# HU-30: solo para demostraciones. Si se define (p. ej. "2027-02-05T08:15"),
# el progreso del trayecto usa esa hora de Colombia en lugar de la actual.
HORA_SIMULADA_PROGRESO = os.getenv("HORA_SIMULADA_PROGRESO", "").strip()
# NEW-05: minutos que una reserva PENDIENTE_PAGO retiene sus cupos. Pendiente
# moverlo a parámetros.
MINUTOS_RETENCION_CUPO = int(os.getenv("MINUTOS_RETENCION_CUPO", "30"))
# HU-58 / TEC-06: secreto de eventos de Wompi para validar la firma del
# webhook. El valor por defecto es solo para el sandbox local.
WOMPI_EVENTS_SECRET = os.getenv("WOMPI_EVENTS_SECRET", "test_events_secreto_demo")
# HU-56 / TEC-07: API_Twilio_SMS para la alerta de pago rechazado. Sin estas
# variables se usa el envío simulado (desarrollo y pruebas).
TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "").strip()
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "").strip()
TWILIO_NUMERO_ORIGEN = os.getenv("TWILIO_NUMERO_ORIGEN", "").strip()
SEGUNDOS_TIMEOUT_TWILIO = float(os.getenv("SEGUNDOS_TIMEOUT_TWILIO", "5"))
MINUTOS_EXPIRACION_TOKEN = int(
    os.getenv(
        "MINUTOS_EXPIRACION_TOKEN",
        os.getenv("MINUTOS_EXPIRACION_JWT", "30"),
    )
)
MINUTOS_EXPIRACION_JWT = int(
    os.getenv("MINUTOS_EXPIRACION_JWT", str(MINUTOS_EXPIRACION_TOKEN))
)

if MAX_INTENTOS_FALLIDOS_LOGIN < 1:
    raise ValueError("MAX_INTENTOS_FALLIDOS_LOGIN debe ser mayor que cero")
if MINUTOS_BLOQUEO_LOGIN < 1:
    raise ValueError("MINUTOS_BLOQUEO_LOGIN debe ser mayor que cero")
if HORAS_VIGENCIA_TOKEN_ACTIVACION < 1:
    raise ValueError("HORAS_VIGENCIA_TOKEN_ACTIVACION debe ser mayor que cero")
if MAX_REENVIOS_ACTIVACION_POR_HORA < 1:
    raise ValueError("MAX_REENVIOS_ACTIVACION_POR_HORA debe ser mayor que cero")
if MINUTOS_INACTIVIDAD_SESION < 1:
    raise ValueError("MINUTOS_INACTIVIDAD_SESION debe ser mayor que cero")
if MINUTOS_EXPIRACION_TOKEN < 1:
    raise ValueError("MINUTOS_EXPIRACION_TOKEN debe ser mayor que cero")
if not Decimal("0") <= TASA_IMPUESTO_PAQUETES < Decimal("1"):
    raise ValueError("TASA_IMPUESTO_PAQUETES debe estar entre 0 y 1 (0.19 = 19 %)")
if SEGUNDOS_TIMEOUT_GOOGLE_MAPS <= 0:
    raise ValueError("SEGUNDOS_TIMEOUT_GOOGLE_MAPS debe ser mayor que cero")
if len(JWT_SECRET_KEY) < 32:
    raise ValueError("JWT_SECRET_KEY debe tener al menos 32 caracteres")
if MINUTOS_EXPIRACION_JWT < 1:
    raise ValueError("MINUTOS_EXPIRACION_JWT debe ser mayor que cero")
