"""Bancos, billeteras y programas que aparecen en las promos.

El usuario marca cuáles tiene. `todos` es especial: promos para cualquier medio de pago.
"""

from app.promos.models import Entity

ENTITIES: tuple[Entity, ...] = (
    # Bancos
    Entity(slug="nacion", name="Banco Nación", kind="banco"),
    Entity(slug="provincia", name="Banco Provincia", kind="banco"),
    Entity(slug="cuentadni", name="Cuenta DNI", kind="billetera"),
    Entity(slug="ciudad", name="Banco Ciudad", kind="banco"),
    Entity(slug="galicia", name="Galicia", kind="banco"),
    Entity(slug="santander", name="Santander", kind="banco"),
    Entity(slug="bbva", name="BBVA", kind="banco"),
    Entity(slug="macro", name="Macro", kind="banco"),
    Entity(slug="icbc", name="ICBC", kind="banco"),
    Entity(slug="patagonia", name="Banco Patagonia", kind="banco"),
    Entity(slug="supervielle", name="Supervielle", kind="banco"),
    Entity(slug="comafi", name="Comafi", kind="banco"),
    Entity(slug="credicoop", name="Credicoop", kind="banco"),
    Entity(slug="columbia", name="Banco Columbia", kind="banco"),
    Entity(slug="hipotecario", name="Hipotecario", kind="banco"),
    Entity(slug="bancodelsol", name="Banco del Sol", kind="banco"),
    Entity(slug="carrefourbanco", name="Carrefour Banco", kind="banco"),
    Entity(slug="tci", name="Tarjeta Coto (TCI)", kind="banco"),
    # Billeteras y tarjetas
    Entity(slug="mercadopago", name="Mercado Pago", kind="billetera"),
    Entity(slug="modo", name="MODO", kind="billetera"),
    Entity(slug="naranjax", name="Naranja X", kind="billetera"),
    Entity(slug="personalpay", name="Personal Pay", kind="billetera"),
    Entity(slug="uala", name="Ualá", kind="billetera"),
    Entity(slug="prex", name="Prex", kind="billetera"),
    Entity(slug="cencopay", name="Cencopay", kind="billetera"),
    Entity(slug="yoy", name="YOY (ICBC)", kind="billetera"),
    Entity(slug="visa", name="Visa débito con el celular (NFC)", kind="billetera"),
    # Programas
    Entity(slug="jubilados", name="Jubilados y pensionados", kind="programa"),
    Entity(slug="anses", name="Beneficios ANSES", kind="programa"),
    Entity(slug="club_lanacion", name="Club LA NACION", kind="programa"),
    Entity(slug="comunidad_coto", name="Comunidad Coto", kind="programa"),
    Entity(slug="masclub", name="MásClub (ChangoMás)", kind="programa"),
    Entity(slug="ciudadania_portena", name="Ciudadanía Porteña", kind="programa"),
    Entity(slug="todos", name="Cualquier medio de pago", kind="programa"),
)

ENTITY_BY_SLUG = {e.slug: e for e in ENTITIES}
