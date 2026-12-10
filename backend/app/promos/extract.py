"""Arma un borrador de promos a partir de la página oficial de una cadena.

Es la parte "con ayuda de IA" de la curación mensual: el modelo lee el texto (o las
imágenes de los banners, como en Día) y devuelve las promos en el formato de `Promo`.
El borrador queda en `data/drafts/` y NO lo usa la app hasta que una persona lo revisa
y lo mueve a `data/`.

Uso:
    python -m app.promos.extract --chain coto --source-url https://www.coto.com.ar/descuentos \
        --text pagina.txt [--image banner1.jpg --image https://.../banner2.jpg]
"""

import argparse
import base64
import json
import mimetypes
from datetime import date
from pathlib import Path

from openai import OpenAI
from pydantic import BaseModel

from app.config import get_settings
from app.promos.catalog import DATA_DIR
from app.promos.entities import ENTITIES
from app.promos.models import Promo, PromoFile

SYSTEM = """Extraés promociones bancarias de supermercados argentinos para una app de compras.

Reglas:
- Cargá descuentos, reintegros y cuotas sin interés de la compra del súper. Ignorá las que
  valen solo en electrodomésticos, ferretería, bazar, textil, etc.
- installments: cantidad de cuotas sin interés; null si no da cuotas. Si solo da cuotas,
  discount_pct = 0. Si da "2 o 3 cuotas" según el monto, cargá una promo por cada opción.
- applies_to: si vale solo en algunos productos o secciones, palabras clave en singular para
  reconocerlos en una lista de compras (ej. "galletita", "cerveza", "lenteja"). Vacío si vale
  en toda la compra. Si dice "productos seleccionados", aclaralo en notes.
- Una promo por combinación distinta de días, porcentaje, tope, canal y condición.
- entity: usá uno de estos slugs si corresponde: {entities}. Si no, inventá uno corto.
- requires: solo si la promo pide algo además de tener el medio de pago (Plan Sueldo,
  segmento, jubilado, membresía). Si la entidad ya es el programa (jubilados, anses,
  club_lanacion, comunidad_coto, ciudadania_portena), dejalo en null.
- excludes: solo rubros que el texto excluye explícitamente.
- cap_amount en pesos sin puntos. Si el tope no dice período, cap_period = compra y aclaralo
  en notes. Si la tarjeta y el legal se contradicen, usá el valor más bajo y anotalo.
- instant = false solo si dice reintegro o devolución posterior.
- No inventes nada: si un dato no está, null.
- Fechas en formato AAAA-MM-DD. Hoy es {today}.
"""


class Extracted(BaseModel):
    promos: list[Promo]


def _image_part(ref: str) -> dict:
    if ref.startswith("http"):
        return {"type": "input_image", "image_url": ref}
    mime = mimetypes.guess_type(ref)[0] or "image/jpeg"
    data = base64.b64encode(Path(ref).read_bytes()).decode()
    return {"type": "input_image", "image_url": f"data:{mime};base64,{data}"}


def extract(
    client: OpenAI, model: str, chain: str, source_url: str, texts: list[str], images: list[str]
) -> Extracted:
    system = SYSTEM.format(
        entities=", ".join(e.slug for e in ENTITIES), today=date.today().isoformat()
    )
    content: list[dict] = [
        {
            "type": "input_text",
            "text": f"Cadena: {chain}\nFuente: {source_url}\n\n" + "\n\n".join(texts),
        }
    ]
    content += [_image_part(ref) for ref in images]
    response = client.responses.parse(
        model=model,
        input=[{"role": "system", "content": system}, {"role": "user", "content": content}],
        text_format=Extracted,
    )
    if response.output_parsed is None:
        raise RuntimeError("El modelo no devolvió promos válidas")
    return response.output_parsed


def diff(old: list[Promo], new: list[Promo]) -> str:
    def key(p: Promo) -> tuple:
        return (p.entity, tuple(p.days), p.discount_pct, p.cap_amount, p.channel, p.requires)

    old_keys, new_keys = {key(p) for p in old}, {key(p) for p in new}
    lines = [
        f"+ {p.id}: {p.discount_pct}% {p.entity} {[d.value for d in p.days]}"
        for p in new
        if key(p) not in old_keys
    ]
    lines += [
        f"- {p.id}: {p.discount_pct}% {p.entity} {[d.value for d in p.days]}"
        for p in old
        if key(p) not in new_keys
    ]
    return "\n".join(lines) or "Sin cambios respecto de lo publicado."


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--chain", required=True)
    ap.add_argument("--source-url", required=True)
    ap.add_argument("--text", action="append", default=[], help="Archivo con texto de la página")
    ap.add_argument("--image", action="append", default=[], help="Imagen (archivo o URL)")
    ap.add_argument("--month", default=date.today().strftime("%Y-%m"))
    args = ap.parse_args()

    settings = get_settings()
    client = OpenAI(api_key=settings.openai_api_key)
    texts = [Path(t).read_text(encoding="utf-8") for t in args.text]
    result = extract(client, settings.openai_model, args.chain, args.source_url, texts, args.image)

    draft = PromoFile(
        chain=args.chain,
        verified_at=date.today(),
        source_url=args.source_url,
        promos=result.promos,
    )
    out_dir = DATA_DIR / "drafts"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"{args.chain}-{args.month}.json"
    out.write_text(
        json.dumps(draft.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    current = [
        p
        for f in DATA_DIR.glob(f"{args.chain}-*.json")
        for p in PromoFile.model_validate_json(f.read_text(encoding="utf-8")).promos
    ]
    print(f"Borrador: {out} ({len(result.promos)} promos)\n")
    print(diff(current, result.promos))
    print("\nRevisalo contra la página oficial y movelo a data/ para publicarlo.")


if __name__ == "__main__":
    main()
