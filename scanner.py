"""Run Safe Top 10 locally and export a dated JSON report and CSV ranking."""

import csv
import json
from argparse import ArgumentParser
from pathlib import Path
from tempfile import NamedTemporaryFile

from app.routes import csv_cell
from app.services.scanner import SafeScanner


TOKEN_COLUMNS = (
    "symbol", "name", "mint", "pool", "liq", "mcap", "vol24", "age_h", "ratio",
    "score", "top10_pct", "lp_locked_pct", "insiders_pct", "gmgn_url", "solscan_url",
)


def _write_export(destination, write, *, encoding):
    with NamedTemporaryFile(dir=destination.parent, mode="w", encoding=encoding, newline="", delete=False) as file:
        temporary = Path(file.name)
        try:
            write(file)
            file.close()
            temporary.replace(destination)
        finally:
            file.close()
            temporary.unlink(missing_ok=True)


def export_results(result, directory):
    directory.mkdir(parents=True, exist_ok=True)
    filename = "safe-top-" + result["scanned_at"][:10]
    json_path = directory / (filename + ".json")
    csv_path = directory / (filename + ".csv")

    def write_json(file):
        json.dump(result, file, ensure_ascii=False, indent=2, allow_nan=False)
        file.write("\n")

    def write_csv(file):
        writer = csv.writer(file)
        writer.writerow(("scanned_at", *TOKEN_COLUMNS))
        for token in result["tokens"]:
            writer.writerow((result["scanned_at"], *(csv_cell(token.get(column)) for column in TOKEN_COLUMNS)))

    _write_export(json_path, write_json, encoding="utf-8")
    _write_export(csv_path, write_csv, encoding="utf-8-sig")
    return json_path, csv_path


def main(argv=None):
    parser = ArgumentParser(description="Filtra tokens de Solana con datos públicos y exporta el ranking.")
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent / "instance" / "safe-top",
                        help="Carpeta para los archivos JSON y CSV (por defecto, instance/safe-top).")
    args = parser.parse_args(argv)
    print("Consultando fuentes públicas. La búsqueda ampliada puede tardar varios minutos...", flush=True)
    result = SafeScanner().scan()
    try:
        json_path, csv_path = export_results(result, args.output_dir)
    except OSError as error:
        parser.exit(1, f"No se pudieron guardar las exportaciones. {error}\n")

    print(f"{result['scanned_at']} | {result['candidates']} candidatos | {len(result['tokens'])} aprobados")
    for token in result["tokens"]:
        print(f"{token['symbol']} | Riesgo {token['score']:g}/100 | {token['gmgn_url']} | {token['solscan_url']}")
    for warning in result["warnings"]:
        print(warning)
    if not result["available"]:
        print("La cobertura de las fuentes fue insuficiente para obtener un resultado verificable.")
    elif not result["tokens"]:
        print("Ningún candidato verificable cumplió todos los filtros.")
    print(f"JSON  {json_path}\nCSV   {csv_path}")
    return 0 if result["available"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
