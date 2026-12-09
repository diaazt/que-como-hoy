"""Cadenas que usa la app y cómo reconocerlas dentro de SEPA.

Se identifican por CUIT (más estable que el id_comercio que asigna SEPA) y, cuando una
misma empresa tiene varias banderas (Cencosud: Vea, Disco, Jumbo), por nombre de bandera.
Datos verificados contra el archivo SEPA del 2026-12-09.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ChainRule:
    slug: str
    display_name: str
    cuit: str
    bandera_name: str | None = None  # None = todas las banderas de esa empresa

    def matches(self, cuit: str, bandera_name: str) -> bool:
        if cuit.strip() != self.cuit:
            return False
        if self.bandera_name is None:
            return True
        return bandera_name.strip().casefold() == self.bandera_name.casefold()


CHAINS: tuple[ChainRule, ...] = (
    ChainRule("carrefour", "Carrefour", cuit="30687310434"),  # INC S.A.
    ChainRule("dia", "Día", cuit="30685849751"),  # DIA Argentina S.A.
    ChainRule("coto", "Coto", cuit="30548083156"),  # Coto CICSA
    ChainRule("changomas", "ChangoMás", cuit="30678138300"),  # DORINKA SRL
    ChainRule("vea", "Vea", cuit="30590360763", bandera_name="Vea"),  # Cencosud
    ChainRule("disco", "Disco", cuit="30590360763", bandera_name="Disco"),  # Cencosud
)

# Códigos ISO 3166-2 que usa SEPA: AR-C = CABA, AR-B = Provincia de Buenos Aires.
# Algunas filas traen el nombre en texto en lugar del código.
PROVINCE_ALIASES = {
    "AR-C": "AR-C",
    "CABA": "AR-C",
    "CAPITAL FEDERAL": "AR-C",
    "CIUDAD AUTONOMA DE BUENOS AIRES": "AR-C",
    "AR-B": "AR-B",
    "BUENOS AIRES": "AR-B",
}
DEFAULT_PROVINCES = frozenset({"AR-C", "AR-B"})


def normalize_province(raw: str) -> str:
    value = raw.strip().upper()
    return PROVINCE_ALIASES.get(value, value)


def match_chain(cuit: str, bandera_name: str) -> ChainRule | None:
    for rule in CHAINS:
        if rule.matches(cuit, bandera_name):
            return rule
    return None
