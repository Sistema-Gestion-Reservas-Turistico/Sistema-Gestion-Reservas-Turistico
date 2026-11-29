from app.domain.entities.categoria_parametro import CategoriaParametro
from app.domain.exceptions.categorias_parametros import (
    CategoriaParametroDuplicadaError,
)
from app.domain.exceptions.valores_categorias_domain import (
    ValorCategoriaDuplicadoError,
)
from app.domain.interfaces.categorias_parametros_domain import (
    CategoriaParametroRepository,
)
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.domain.models.paquete_turistico import NIVEL_EXIGENCIA, TIPO_TURISMO


# (clave, nombre, descripción, [(código, nombre), ...])
_PARAMETROS_INICIALES = (
    (
        TIPO_TURISMO,
        "Tipo de turismo",
        "Categorías de turismo de los paquetes",
        (
            ("AVENTURA", "Aventura"),
            ("ECOTURISMO", "Ecoturismo"),
            ("CULTURAL", "Cultural"),
            ("GASTRONOMICO", "Gastronómico"),
        ),
    ),
    (
        NIVEL_EXIGENCIA,
        "Nivel de exigencia",
        "Nivel de exigencia física del paquete",
        (
            ("BAJO", "Bajo"),
            ("MEDIO", "Medio"),
            ("ALTO", "Alto"),
        ),
    ),
)


class CargarParametrosPaquetes:
    """Siembra las categorías de parámetros que usan los paquetes (HU-46).

    Es idempotente: no duplica categorías ni valores que ya existan.
    """

    def __init__(
        self,
        categorias: CategoriaParametroRepository,
        valores: ValoresCategoriaRepository,
    ) -> None:
        self._categorias = categorias
        self._valores = valores

    def ejecutar(self) -> None:
        for clave, nombre, descripcion, valores_iniciales in _PARAMETROS_INICIALES:
            self._asegurar_categoria(clave, nombre, descripcion)
            existentes = {
                valor.codigo.casefold() for valor in self._valores.listar(clave)
            }
            for orden, (codigo, nombre_valor) in enumerate(valores_iniciales, start=1):
                if codigo.casefold() in existentes:
                    continue
                try:
                    self._valores.crear(
                        categoria=clave,
                        codigo=codigo,
                        nombre=nombre_valor,
                        descripcion=nombre_valor,
                        orden=orden,
                    )
                except ValorCategoriaDuplicadoError:
                    continue

    def _asegurar_categoria(self, clave: str, nombre: str, descripcion: str) -> None:
        if any(
            item.clave.casefold() == clave.casefold()
            for item in self._categorias.listar()
        ):
            return
        try:
            self._categorias.crear(
                CategoriaParametro(id=0, clave=clave, nombre=nombre, descripcion=descripcion)
            )
        except CategoriaParametroDuplicadaError:
            pass
