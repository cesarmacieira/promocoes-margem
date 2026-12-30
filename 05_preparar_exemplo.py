"""ETAPA 5 - Monta o arquivo de exemplo: vendas e descontos reais, preços e custos em reais simulados."""
import importlib

import numpy as np
import pandas as pd
import polars as pl

import config as C

produtos_exemplo = importlib.import_module("03_treinar").produtos_exemplo


def main() -> None:
    z = np.load(C.PROC / "painel.npz")
    z = {k: z[k] for k in z.files}
    prods = produtos_exemplo(z)
    n = (~np.isnan(z["Q"])).sum(1)
    linhas = [i for p in prods for i in sorted(np.nonzero((z["prod"] == p) & (z["city"] == C.CIDADE_EXEMPLO))[0], key=lambda i: -n[i])[:C.LOJAS_EXEMPLO]]
    pares = pl.DataFrame({"store_id": z["store"][linhas], "product_id": z["prod"][linhas]})
    d = (pl.scan_parquet(C.BRUTOS / "frn_lt" / "train.parquet").select("store_id", "product_id", "dt", "sale_amount", "discount", "second_category_id")
         .with_columns(pl.col("store_id", "product_id").cast(pl.Int64)).join(pares.with_columns(pl.all().cast(pl.Int64)).lazy(), on=["store_id", "product_id"]).collect())
    rng = np.random.default_rng(C.SEMENTE)
    preco = {p: round(float(rng.uniform(4, 32)), 1) - .01 for p in prods}
    margem = {p: float(rng.uniform(.22, .42)) for p in prods}
    x = d.with_columns(q=pl.col("sale_amount") * C.UNIDADE, desc=(1 - pl.col("discount")).clip(0, .9)).group_by("product_id", "dt").agg(
        pl.col("q").sum().round().alias("q"), ((pl.col("q") * pl.col("desc")).sum() / pl.col("q").sum()).alias("dq"), pl.col("desc").mean().alias("dm"), pl.first("second_category_id")).sort("product_id", "dt").to_pandas()
    x = x[x.q > 0]
    x["d"] = x.dq.fillna(x.dm)
    cheio = x.product_id.map(preco) * np.where(x["dt"] >= "2024-07-01", 1.04, 1.0)      # um reajuste de 4% no meio do período
    saida = pd.DataFrame({"Data": pd.to_datetime(x["dt"]).dt.strftime("%d/%m/%Y"), "Produto": "Produto " + x.product_id.astype(str).str.zfill(3), "Categoria": "Categoria " + x.second_category_id.astype(str).str.zfill(2),
                          "Quantidade": x.q.astype(int), "Valor vendido": (x.q * cheio * (1 - x.d)).round(2), "Preço sem desconto": cheio.round(2), "Custo por unidade": (cheio * (1 - x.product_id.map(margem))).round(2)})
    C.APP.mkdir(exist_ok=True)
    saida.to_csv(C.APP / "exemplo_vendas.csv", sep=";", decimal=",", index=False, encoding="utf-8-sig")
    print(len(saida), "linhas", saida.Produto.nunique(), "produtos", saida.head(3).to_string())


if __name__ == "__main__":
    main()
