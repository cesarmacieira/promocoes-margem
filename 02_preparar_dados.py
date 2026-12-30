"""ETAPA 2 - Junta as vendas em semanas completas: uma linha por produto e loja (base principal) ou por produto (segunda base)."""
import datetime as dt
import json

import numpy as np
import polars as pl
import pyreadr

import config as C
from promo.painel import Painel, episodios


MINIMO = 200      # unidades no ano: abaixo disso a amostra de 2.469 famílias é pequena demais


def segundo_varejista() -> dict:
    t = next(iter(pyreadr.read_r(str(C.BRUTOS / "cj" / "transactions.rds")).values()))
    p = pyreadr.read_r(str(C.BRUTOS / "cj" / "products.rda"))["products"]
    p = p[~p.department.isin(["FUEL", "MISCELLANEOUS", "COUPON"])]
    t = t[(t.quantity > 0) & (t.sales_value > 0) & t.week.between(1, 52)].merge(p[["product_id", "product_category"]], on="product_id")
    t["cheio"] = t.sales_value + t.retail_disc + t.coupon_match_disc
    g = t.groupby(["product_id", "week"]).agg(q=("quantity", "sum"), v=("sales_value", "sum"), c=("cheio", "sum")).reset_index()
    tot = g.groupby("product_id").agg(q=("q", "sum"), n=("week", "nunique"))
    ids = tot[(tot.q >= MINIMO) & (tot.n >= 45)].index
    g = g[g.product_id.isin(ids)]
    g["d"] = 1 - g.v / g.c
    grade = lambda c: g.pivot(index="product_id", columns="week", values=c).reindex(index=ids, columns=range(1, 53))
    q, d = grade("q").fillna(0).to_numpy(float), grade("d").fillna(0).clip(0, .9).to_numpy(float)
    cat = p.set_index("product_id").product_category.reindex(ids).astype(str)
    np.savez(C.PROC / "painel_eua.npz", Q=q, D=d, prod=np.arange(len(ids)), cat=np.unique(cat, return_inverse=True)[1], city=np.zeros(len(ids), int))
    z = Painel(q, d, np.arange(len(ids)), np.unique(cat, return_inverse=True)[1], np.zeros(len(ids), int))
    i, a, b = episodios(z.promo, z.limpa)
    return dict(transacoes=len(t), produtos=len(ids), semanas=52, promocoes=len(i), promocoes_ate_12=int((b - a <= 12).sum()), venda_media_semana=float(q.mean()), categorias=int(cat.nunique()))


def main() -> None:
    d = (pl.scan_parquet(C.BRUTOS / "frn_lt" / "train.parquet").select("city_id", "store_id", "product_id", "second_category_id", "dt", "sale_amount", "discount")
         .with_columns(pl.col("dt").str.to_date(), q=pl.col("sale_amount") * C.UNIDADE, d=(1 - pl.col("discount")).clip(0, .9)).with_columns(sem=pl.col("dt").dt.truncate("1w")))
    w = d.group_by("city_id", "store_id", "product_id", "sem").agg(pl.col("q").sum(), pl.col("d").mean(), pl.len().alias("dias"), pl.first("second_category_id")).collect()
    diarias = int(w["dias"].sum())
    w = w.filter(pl.col("dias") == 7).sort("product_id", "store_id", "sem")
    s = w.select("city_id", "store_id", "product_id", "second_category_id").unique(["city_id", "store_id", "product_id"], maintain_order=True).with_row_index("s")
    w = w.join(s.select("s", "city_id", "store_id", "product_id"), on=["city_id", "store_id", "product_id"])
    t = ((w["sem"] - dt.date.fromisoformat(C.INICIO)).dt.total_days() // 7).to_numpy()
    Q, D = np.full((len(s), t.max() + 1), np.nan), np.zeros((len(s), t.max() + 1))
    Q[w["s"], t], D[w["s"], t] = w["q"], w["d"]
    cid = s["city_id"].to_numpy().astype(int)
    prod, cat = s["product_id"].to_numpy().astype(int), cid * 1000 + s["second_category_id"].to_numpy().astype(int)
    C.PROC.mkdir(parents=True, exist_ok=True)
    np.savez(C.PROC / "painel.npz", Q=Q, D=D, prod=prod, cat=cat, city=cid, store=s["store_id"].to_numpy().astype(int))
    p = Painel(Q, D, prod, cat, cid)
    i, a, b = episodios(p.promo, p.limpa)
    r = dict(linhas_diarias=diarias, semanas=len(w), series=len(s), produtos=len(np.unique(prod)), lojas=int(s["store_id"].n_unique()), cidades=len(np.unique(cid)), semanas_calendario=Q.shape[1],
             semanas_promocao=int(p.promo.sum()), semanas_limpas=int(p.limpa.sum()), promocoes=len(i), promocoes_ate_12=int((b - a <= 12).sum()), duracao_mediana=float(np.median(b - a)),
             desconto_medio=float(p.d[p.promo].mean()))
    r["eua"] = segundo_varejista()
    C.RELATORIOS.mkdir(exist_ok=True)
    (C.RELATORIOS / "dados.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
    print(r)


if __name__ == "__main__":
    main()
