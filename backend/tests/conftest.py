import io
import zipfile
from pathlib import Path

import pytest

COMERCIO_HEADER = (
    "id_comercio|id_bandera|comercio_cuit|comercio_razon_social|comercio_bandera_nombre|"
    "comercio_bandera_url|comercio_ultima_actualizacion|comercio_version_sepa"
)
SUCURSALES_HEADER = (
    "id_comercio|id_bandera|id_sucursal|sucursales_nombre|sucursales_tipo|sucursales_calle|"
    "sucursales_numero|sucursales_latitud|sucursales_longitud|sucursales_observaciones|"
    "sucursales_barrio|sucursales_codigo_postal|sucursales_localidad|sucursales_provincia|"
    "sucursales_lunes_horario_atencion|sucursales_martes_horario_atencion|"
    "sucursales_miercoles_horario_atencion|sucursales_jueves_horario_atencion|"
    "sucursales_viernes_horario_atencion|sucursales_sabado_horario_atencion|"
    "sucursales_domingo_horario_atencion"
)
PRODUCTOS_HEADER = (
    "id_comercio|id_bandera|id_sucursal|id_producto|productos_ean|productos_descripcion|"
    "productos_cantidad_presentacion|productos_unidad_medida_presentacion|productos_marca|"
    "productos_precio_lista|productos_precio_referencia|productos_cantidad_referencia|"
    "productos_unidad_medida_referencia|productos_precio_unitario_promo1|"
    "productos_leyenda_promo1|productos_precio_unitario_promo2|productos_leyenda_promo2"
)
HOURS = "|".join(["08:00 a 22:00"] * 7)


def _csv(header: str, rows: list[str]) -> bytes:
    # Igual que el archivo real: CRLF, línea en blanco y pie de página.
    body = (
        "\r\n".join([header, *rows])
        + "\r\n \r\nUltima actualizacion: 2026-12-08T16:00:01-03:00\r\n"
    )
    return body.encode("utf-8")


def _company_zip(comercio: list[str], sucursales: list[str], productos: list[str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("comercio.csv", _csv(COMERCIO_HEADER, comercio))
        zf.writestr("sucursales.csv", _csv(SUCURSALES_HEADER, sucursales))
        zf.writestr("productos.csv", _csv(PRODUCTOS_HEADER, productos))
    return buf.getvalue()


@pytest.fixture
def sepa_zip(tmp_path: Path) -> Path:
    """Zip diario chico con las mismas rarezas que el SEPA real."""
    cencosud = _company_zip(
        comercio=[
            "9|1|30590360763|Cencosud S.A.|Vea||2026-12-08T16:00:04-03:00|1.0",
            "9|2|30590360763|Cencosud S.A.|Disco||2026-12-08T16:00:04-03:00|1.0",
            "9|3|30590360763|Cencosud S.A.|Jumbo||2026-12-08T16:00:04-03:00|1.0",
        ],
        sucursales=[
            f"9|1|180|Vea Caballito|Supermercado|Rivadavia|5000|-34.61|-58.43||Caballito|C1424|CAPITAL FEDERAL|AR-C|{HOURS}",
            f"9|2|200|Disco Palermo|Supermercado|Santa Fe|3200|-34.58|-58.41||Palermo|C1425|CAPITAL FEDERAL|AR-C|{HOURS}",
            f"9|3|5231|Jumbo Palermo|Hipermercado|Bullrich|345|-34.57|-58.42||Palermo|C1425|CAPITAL FEDERAL|AR-C|{HOURS}",
            f"9|1|900|Vea Córdoba|Supermercado|Colón|100|-31.4|-64.18||Centro|X5000|CORDOBA|AR-X|{HOURS}",
        ],
        productos=[
            "9|1|180|7790000000011|1|PECHUGA DE POLLO S/PIEL X KG|1.00|kgm|GRANJA|8990.00|8990.00|1|kgm|7990.00|2x1 jueves||",
            "9|1|180|0000000001052|0|botella coca cola x 2 lt. PVC-2-lt.|2.00|lt.|SIN MARCA|1.19|.60|1|lt.||||",
            "9|2|200|7790000000028|1|TAPAS PARA TARTA  HOJALDRE X 400 GRS|400|GRM|LA SALTEÑA|2150,50|5376.25|1|kgm||||",
            "9|2|200|7790000000035|1|TAPAS PARA TARTA INTEGRALES X 400 GRS|400|GRM|LA SALTEÑA|2900.00|7250.00|1|kgm||||",
            "9|2|200|7790000000042|1|VINO MALBEC BOT-750-ml.|0.75|ml|LOTE NEGRO|9000.00|12000.00|1|lt||||",
            "9|3|5231|7790000000011|1|PECHUGA DE POLLO S/PIEL X KG|1.00|kgm|GRANJA|9500.00|9500.00|1|kgm||||",
            "9|1|900|7790000000011|1|PECHUGA DE POLLO S/PIEL X KG|1.00|kgm|GRANJA|8000.00|8000.00|1|kgm||||",
        ],
    )
    otro = _company_zip(
        comercio=[
            "4|1|30537679855|ESTACION LIMA S.A.|ESTACION LIMA S.A.||2026-12-08T16:00:04-03:00|1.0"
        ],
        sucursales=[
            f"4|1|289|LIMA|Autoservicio|LIMA|899|-34.6|-58.38||Monserrat|C1073|CAPITAL FEDERAL|AR-C|{HOURS}"
        ],
        productos=[
            "4|1|289|7791813434412|1|7UP FREE PET X 1.5L|1.00|unidad| |5000.00|5000.00|1|unidad||||"
        ],
    )
    path = tmp_path / "sepa_miercoles.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as outer:
        outer.writestr("2026-12-09/", b"")
        outer.writestr("2026-12-09/sepa_1_comercio-sepa-9_2026-12-09_09-05-11.zip", cencosud)
        outer.writestr("2026-12-09/sepa_1_comercio-sepa-4_2026-12-09_09-05-11.zip", otro)
    return path


@pytest.fixture(autouse=True)
def no_catalog(request, monkeypatch):
    """Los tests del camino con IA usan platos e ingredientes que también están en el
    catálogo (tarta de pollo, pechuga): acá se lo apaga. Los del catálogo llevan
    @pytest.mark.catalog."""
    if request.node.get_closest_marker("catalog"):
        return
    from app import catalog

    monkeypatch.setattr(catalog, "ingredient", lambda name: None)
    monkeypatch.setattr(catalog, "dish", lambda name: None)
    monkeypatch.setattr(catalog, "dish_photos", lambda: {})
