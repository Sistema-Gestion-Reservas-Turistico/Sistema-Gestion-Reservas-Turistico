"""HU-32: tarjetas resumidas de alojamientos activos, paginadas."""

from app.domain.entities.alojamiento import Alojamiento
from app.domain.exceptions.listado_alojamientos import (
    ParametroListadoInvalidoError,
    PersistenciaListadoAlojamientosError,
)
from app.domain.interfaces.alojamiento import AlojamientoRepository
from app.domain.interfaces.territorio import TerritorioRepository
from app.domain.models.listado_alojamientos import (
    MENSAJE_ALOJAMIENTOS,
    MENSAJE_SIN_ALOJAMIENTOS,
    PAGINA_POR_DEFECTO,
    TAMANO_POR_DEFECTO,
    AlojamientoTarjeta,
    ListadoAlojamientosData,
    ListadoAlojamientosResponse,
)


Parametro = int | str | None


class ConsultarListadoAlojamientosUseCase:
    def __init__(
        self, alojamientos: AlojamientoRepository, territorios: TerritorioRepository
    ) -> None:
        self._alojamientos = alojamientos
        self._territorios = territorios

    def ejecutar(
        self,
        id_municipio: Parametro = None,
        pagina: Parametro = None,
        tamano: Parametro = None,
    ) -> ListadoAlojamientosResponse:
        # 1. Parámetros (400): el mensaje nombra el que falló.
        municipio_filtro = _entero_positivo(id_municipio, "id_municipio", None, "un entero positivo")
        numero_pagina = _entero_positivo(pagina, "pagina", PAGINA_POR_DEFECTO)
        tamano_pagina = _entero_positivo(tamano, "tamano", TAMANO_POR_DEFECTO)

        try:
            # 2. Activos, de municipios habilitados y, si se pidió, del municipio.
            municipios: dict[int, object] = {}
            candidatos = []
            for alojamiento in self._alojamientos.listar_activos():
                if municipio_filtro is not None and alojamiento.id_municipio != municipio_filtro:
                    continue
                if alojamiento.id_municipio not in municipios:
                    municipios[alojamiento.id_municipio] = self._territorios.obtener_municipio(
                        alojamiento.id_municipio
                    )
                municipio = municipios[alojamiento.id_municipio]
                if municipio is not None and municipio.habilitado:
                    candidatos.append((alojamiento, municipio.nombre))
        except Exception as error:
            raise PersistenciaListadoAlojamientosError() from error

        candidatos.sort(key=lambda par: par[0].id_alojamiento)
        inicio = (numero_pagina - 1) * tamano_pagina
        tarjetas = [
            _a_tarjeta(alojamiento, nombre_municipio)
            for alojamiento, nombre_municipio in candidatos[inicio : inicio + tamano_pagina]
        ]
        data = ListadoAlojamientosData(
            id_municipio=municipio_filtro,
            pagina=numero_pagina,
            total=len(candidatos),
            alojamientos=tarjetas,
        )
        if not tarjetas:
            return ListadoAlojamientosResponse(MENSAJE_SIN_ALOJAMIENTOS, data, False)
        return ListadoAlojamientosResponse(MENSAJE_ALOJAMIENTOS, data, True)


def _a_tarjeta(alojamiento: Alojamiento, municipio: str) -> AlojamientoTarjeta:
    precio = min(h.precio_noche for h in alojamiento.habitaciones)
    return AlojamientoTarjeta(
        id_alojamiento=alojamiento.id_alojamiento,
        nombre=alojamiento.nombre,
        municipio=municipio,
        precio_desde=int(precio) if precio == int(precio) else float(precio),
        imagen_url=alojamiento.imagenes[0] if alojamiento.imagenes else None,
    )


def _entero_positivo(valor: Parametro, nombre: str, por_defecto: int | None, regla: str = "un entero mayor a 0"):
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        return por_defecto
    if isinstance(valor, str):
        texto = valor.strip()
        valor = int(texto) if texto.isascii() and texto.isdigit() else 0
    if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
        raise ParametroListadoInvalidoError(nombre, regla)
    return valor
