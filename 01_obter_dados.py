"""ETAPA 1 - Baixa as bases públicas: FreshRetailNet-LT (CC BY 4.0) e Complete Journey (CC0)."""
import urllib.request

import config as C


def baixar(url: str, destino) -> None:
    if destino.exists():
        return print("já existe", destino.name)
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_suffix(".parcial")
    with urllib.request.urlopen(url, timeout=120) as r, open(parcial, "wb") as f:
        total, feito = int(r.headers.get("Content-Length") or 0), 0
        while b := r.read(1 << 20):
            f.write(b)
            feito += len(b)
    if total and feito != total:
        raise OSError(f"{destino.name}: baixados {feito} de {total} bytes; rode de novo")
    parcial.rename(destino)
    print("baixado", destino.name, feito // 10**6, "MB")


if __name__ == "__main__":
    baixar(C.HF, C.BRUTOS / "frn_lt" / "train.parquet")
    for nome in ("transactions.rds", "products.rda"):
        baixar(C.CJ + nome, C.BRUTOS / "cj" / nome)
