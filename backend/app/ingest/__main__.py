"""Uso:

python -m app.ingest                      # descarga el último SEPA y lo carga
python -m app.ingest --zip sepa.zip --date 2026-12-09
"""

import argparse
import logging
from datetime import date
from pathlib import Path

import psycopg

from app.config import get_settings
from app.ingest.download import download_latest
from app.ingest.load import load_sepa_zip


def main() -> None:
    parser = argparse.ArgumentParser(description="Carga precios SEPA en Postgres")
    parser.add_argument("--zip", type=Path, help="Zip diario ya descargado")
    parser.add_argument("--date", type=date.fromisoformat, help="Fecha de los precios")
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    if args.zip:
        zip_path, price_date = args.zip, args.date or date.today()
    else:
        zip_path, price_date = download_latest(args.data_dir)

    with psycopg.connect(get_settings().database_url) as conn:
        counts = load_sepa_zip(conn, zip_path, price_date)
    for chain, n in sorted(counts.items()):
        logging.info("%s: %d precios", chain, n)


if __name__ == "__main__":
    main()
