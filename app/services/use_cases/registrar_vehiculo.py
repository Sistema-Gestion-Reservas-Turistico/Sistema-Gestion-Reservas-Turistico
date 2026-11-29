from datetime import date

from app.domain.entities.ruta_transporte import (
    ESTADO_VEHICULO_ACTIVO,
    FORMATO_PLACA,
    Vehiculo,
    normalizar_placa,
)
from app.domain.exceptions.vehiculo import (
    DatosVehiculoInvalidosError,
    PersistenciaVehiculoError,
    PlacaDuplicadaError,
)
from app.domain.interfaces.ruta_transporte import VehiculoRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.domain.models.vehiculo import (
    MENSAJE_VEHICULO_REGISTRADO,
    RegistrarVehiculoCreate,
    RegistrarVehiculoResponse,
    VehiculoData,
)
from app.services.use_cases.listar_parametros_transporte import TIPO_VEHICULO


ANIO_MODELO_MINIMO = 1900
LONGITUD_MAXIMA_MARCA = 50


def anio_modelo_maximo() -> int:
    """Se aceptan modelos del año siguiente (se venden desde el año anterior)."""
    return date.today().year + 1


class RegistrarVehiculoUseCase:
    """HU-21: registra la ficha técnica de un vehículo en estado ACTIVO."""

    def __init__(
        self,
        vehiculos: VehiculoRepository,
        valores: ValoresCategoriaRepository,
    ) -> None:
        self._vehiculos = vehiculos
        self._valores = valores

    def ejecutar(self, datos: RegistrarVehiculoCreate) -> RegistrarVehiculoResponse:
        # 1. Formato de los datos (400).
        placa = self._validar_placa(datos.placa)
        marca = self._validar_marca(datos.marca)
        modelo_anio = self._validar_modelo_anio(datos.modelo_anio)
        capacidad = self._validar_capacidad(datos.capacidad)
        tipo = datos.tipo_vehiculo
        if tipo is None or not tipo.strip():
            raise DatosVehiculoInvalidosError("El tipo de vehículo es obligatorio")

        # 2. El tipo debe ser un valor activo de TIPO_VEHICULO (400).
        tipo_vehiculo = self._tipo_vehiculo_activo(tipo.strip())

        # 3. Registro en estado ACTIVO (409 si la placa ya existe).
        vehiculo = Vehiculo(
            id_vehiculo=0,
            placa=placa,
            marca=marca,
            modelo_anio=modelo_anio,
            capacidad=capacidad,
            tipo_vehiculo=tipo_vehiculo,
            estado=ESTADO_VEHICULO_ACTIVO,
        )
        try:
            registrado = self._vehiculos.registrar(vehiculo)
        except PlacaDuplicadaError:
            raise
        except Exception as error:
            raise PersistenciaVehiculoError() from error

        return RegistrarVehiculoResponse(
            mensaje=MENSAJE_VEHICULO_REGISTRADO,
            data=VehiculoData.desde_vehiculo(registrado),
        )

    @staticmethod
    def _validar_placa(placa: str | None) -> str:
        if placa is None or not placa.strip():
            raise DatosVehiculoInvalidosError("La placa es obligatoria")
        normalizada = normalizar_placa(placa)
        if not FORMATO_PLACA.fullmatch(normalizada):
            raise DatosVehiculoInvalidosError(
                "La placa debe tener el formato AAA123 (tres letras y tres números)"
            )
        return normalizada

    @staticmethod
    def _validar_marca(marca: str | None) -> str:
        if marca is None or not marca.strip():
            raise DatosVehiculoInvalidosError("La marca es obligatoria")
        if len(marca.strip()) > LONGITUD_MAXIMA_MARCA:
            raise DatosVehiculoInvalidosError(
                f"La marca no puede superar {LONGITUD_MAXIMA_MARCA} caracteres"
            )
        return marca.strip()

    @staticmethod
    def _validar_modelo_anio(modelo_anio: int | None) -> int:
        if modelo_anio is None:
            raise DatosVehiculoInvalidosError("El año del modelo es obligatorio")
        maximo = anio_modelo_maximo()
        if (
            isinstance(modelo_anio, bool)
            or not isinstance(modelo_anio, int)
            or not ANIO_MODELO_MINIMO <= modelo_anio <= maximo
        ):
            raise DatosVehiculoInvalidosError(
                f"El año del modelo debe ser un entero entre {ANIO_MODELO_MINIMO} y {maximo}"
            )
        return modelo_anio

    @staticmethod
    def _validar_capacidad(capacidad: int | None) -> int:
        if (
            capacidad is None
            or isinstance(capacidad, bool)
            or not isinstance(capacidad, int)
            or capacidad <= 0
        ):
            raise DatosVehiculoInvalidosError(
                "La capacidad debe ser un número entero mayor a 0"
            )
        return capacidad

    def _tipo_vehiculo_activo(self, codigo: str) -> str:
        """Devuelve el código tal como está registrado en parámetros."""
        try:
            activos = self._valores.listar_activos(TIPO_VEHICULO)
        except Exception as error:
            raise PersistenciaVehiculoError() from error
        for valor in activos:
            if valor.codigo.casefold() == codigo.casefold():
                return valor.codigo
        raise DatosVehiculoInvalidosError(
            "El tipo de vehículo indicado no es un valor activo de la categoría TIPO_VEHICULO"
        )
