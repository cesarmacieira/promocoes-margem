"""Leitura do histórico enviado pelo varejista e montagem do painel semanal."""
from __future__ import annotations

import csv
import io
import re
import unicodedata

import numpy as np
import pandas as pd

from promo.painel import Painel

CAMPOS = {   # campo: (rótulo, obrigatório, nomes aceitos na sugestão automática)
    "data": ("Data", True, ("data", "dia", "date", "semana", "week", "dt")),
    "produto": ("Produto", True, ("produto", "sku", "descricao", "item", "product", "codigo", "ean")),
    "quantidade": ("Quantidade vendida", True, ("quantidade", "qtd", "qtde", "unidades", "quantity", "units", "volume")),
    "valor": ("Valor vendido (R$)", True, ("valor vendido", "valor total", "valor", "receita", "faturamento", "venda", "vendas", "sales", "total")),
    "preco_cheio": ("Preço sem desconto (R$)", False, ("preco sem desconto", "preco cheio", "preco normal", "preco tabela", "preco regular", "regular price", "preco de")),
    "custo": ("Custo por unidade (R$)", False, ("custo por unidade", "custo unitario", "custo", "cmv", "cost")),
    "categoria": ("Categoria", False, ("categoria", "departamento", "secao", "grupo", "category", "familia")),
    "loja": ("Loja", False, ("loja", "filial", "unidade", "store", "pdv")),
}
MAX_LINHAS, MAX_SERIES, MIN_SEMANAS = 2_000_000, 6_000, 12


class ErroArquivo(ValueError):
    """Problema no arquivo que o usuário consegue resolver."""


def _limpo(s) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def ler(nome: str, dados: bytes) -> pd.DataFrame:
    if nome.lower().endswith((".xlsx", ".xlsm")):
        try:
            df = pd.read_excel(io.BytesIO(dados), dtype=object)
        except Exception as e:
            raise ErroArquivo("Não consegui abrir a planilha. Salve de novo como .xlsx ou .csv e envie outra vez.") from e
    else:
        for cod in ("utf-8-sig", "cp1252"):
            try:
                texto = dados.decode(cod)
                break
            except UnicodeDecodeError:
                continue
        else:
            raise ErroArquivo("Não consegui ler o texto do arquivo. Salve como CSV UTF-8.")
        try:
            sep = csv.Sniffer().sniff(texto[:5000].split("\n")[0], ";,\t|").delimiter
        except csv.Error:
            raise ErroArquivo("Não encontrei as colunas. Use ponto e vírgula, vírgula ou tabulação entre elas.") from None
        try:
            df = pd.read_csv(io.StringIO(texto), sep=sep, dtype=str)
        except Exception as e:
            raise ErroArquivo("O arquivo tem linhas com número diferente de colunas.") from e
    df.columns = [str(c).strip() for c in df.columns]
    df = df.dropna(how="all")
    if df.empty:
        raise ErroArquivo("O arquivo está vazio.")
    if len(df) > MAX_LINHAS:
        raise ErroArquivo(f"O arquivo tem {len(df):,} linhas; o limite é {MAX_LINHAS:,}. Envie por semana ou menos produtos.".replace(",", "."))
    return df


def sugerir(colunas) -> dict:
    """Escolhe a coluna mais provável para cada campo pelo nome."""
    livres, mapa = {c: _limpo(c) for c in colunas}, {}
    for exato in (True, False):
        for campo, (_, _, nomes) in CAMPOS.items():
            if campo in mapa:
                continue
            for n in nomes:
                c = next((c for c, l in livres.items() if (l == n if exato else re.search(rf"\b{n}\b", l))), None)
                if c is not None:
                    mapa[campo] = c
                    livres.pop(c)
                    break
    return mapa


def numero(s: pd.Series) -> pd.Series:
    """Aceita 1.234,56 e 1234.56."""
    if pd.api.types.is_numeric_dtype(s):
        return s.astype(float)
    t = s.astype(str).str.replace(r"[R$\s\u00a0]", "", regex=True)
    virg = t.str.contains(",", regex=False)
    if virg.any():
        so_milhar = t.str.fullmatch(r"-?\d{1,3}(\.\d{3})+")
        t = t.where(~(virg | so_milhar), t.str.replace(".", "", regex=False)).str.replace(",", ".", regex=False)
    return pd.to_numeric(t, errors="coerce")


def data(s: pd.Series) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(s):
        return s
    t = s.astype(str).str.strip().str.slice(0, 19)
    iso = t.str.match(r"\d{4}-\d{1,2}-\d{1,2}")
    r = pd.to_datetime(t.where(iso), errors="coerce", format="mixed")
    return r.fillna(pd.to_datetime(t.where(~iso), errors="coerce", format="mixed", dayfirst=True))


def _regular(p: np.ndarray, k: int = 8) -> np.ndarray:
    """Preço sem desconto estimado: o menor entre o usual das 8 semanas anteriores e o das 8 seguintes.

    Assim, um reajuste definitivo não é confundido com promoção."""
    S, T = p.shape
    r = np.full((S, T), np.nan)
    with np.errstate(all="ignore"):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            for t in range(T):
                a = np.nanquantile(p[:, max(t - k, 0):t + 1], .8, axis=1)
                d = np.nanquantile(p[:, t:t + k + 1], .8, axis=1)
                r[:, t] = np.fmin(a, d) if 0 < t < T - 1 else np.where(t == 0, d, a)
    return np.fmax(r, p)


class Historico:
    """Painel semanal com preços e custos, pronto para a análise."""

    def __init__(self, df: pd.DataFrame, mapa: dict, margem: float = .30):
        falta = [CAMPOS[c][0] for c in CAMPOS if CAMPOS[c][1] and not mapa.get(c)]
        if falta:
            raise ErroArquivo("Indique a coluna de: " + ", ".join(falta) + ".")
        x = pd.DataFrame({"data": data(df[mapa["data"]]), "produto": df[mapa["produto"]].astype(str).str.strip(),
                          "q": numero(df[mapa["quantidade"]]), "v": numero(df[mapa["valor"]])})
        for c in ("preco_cheio", "custo"):
            x[c] = numero(df[mapa[c]]) if mapa.get(c) else np.nan
        for c in ("categoria", "loja"):
            x[c] = df[mapa[c]].astype(str).str.strip() if mapa.get(c) else "Todas"
        n0 = len(x)
        x = x[x.data.notna() & x.q.notna() & x.v.notna() & (x.q >= 0) & (x.v >= 0) & ~x.produto.isin(["", "nan", "None"])]
        self.descartadas = n0 - len(x)
        if self.descartadas > .5 * n0:
            raise ErroArquivo("Mais da metade das linhas tem data, quantidade ou valor inválido. Confira as colunas escolhidas.")
        self.tem_custo, self.tem_cheio = bool(mapa.get("custo")), bool(mapa.get("preco_cheio"))
        dias = np.sort(x.data.dt.normalize().unique())
        x["dia"] = x.data.dt.normalize()
        x["sem"] = x.dia - pd.to_timedelta(x.dia.dt.weekday, unit="D")
        self.semanal = len(dias) < 2 or np.median(np.diff(dias).astype("timedelta64[D]").astype(int)) >= 6
        if not self.semanal:      # semanas incompletas nas pontas não representam a venda da semana
            ini, fim = x.dia.min(), x.dia.max()
            x = x[(x["sem"] >= ini) & (x["sem"] + pd.Timedelta(days=6) <= fim)]
        if x.empty:
            raise ErroArquivo("Não há nenhuma semana completa no arquivo.")
        s = x.groupby(["produto", "loja"], sort=True).agg(categoria=("categoria", "first"), total=("q", "sum")).reset_index()
        if len(s) > MAX_SERIES:
            raise ErroArquivo(f"São {len(s)} combinações de produto e loja; o limite é {MAX_SERIES}. Envie uma parte por vez.")
        sems = pd.date_range(x["sem"].min(), x["sem"].max(), freq="7D")
        if len(sems) < MIN_SEMANAS:
            raise ErroArquivo(f"O arquivo cobre {len(sems)} semanas. São necessárias pelo menos {MIN_SEMANAS}, de preferência um ano ou mais.")
        s["i"] = np.arange(len(s))
        x = x.merge(s[["produto", "loja", "i"]], on=["produto", "loja"])
        x["t"] = ((x["sem"] - sems[0]).dt.days // 7).astype(int)
        forma = (len(s), len(sems))

        def grade(col):
            m = np.full(forma, np.nan)
            m[col.index.get_level_values(0), col.index.get_level_values(1)] = col.to_numpy()
            return m
        g = x.groupby(["i", "t"])
        self.q, self.v = grade(g.q.sum()), grade(g.v.sum())
        viva = ~np.isnan(self.q)
        self.q = _preenche_zero(self.q)
        self.v = np.where(np.isnan(self.v) & ~np.isnan(self.q), 0, self.v)
        with np.errstate(all="ignore"):
            preco = np.where(self.q > 0, self.v / self.q, np.nan)
        # custo e preço sem desconto: média da semana ponderada pela quantidade
        def media(c):
            y = x[x[c].notna() & (x.q > 0)]
            h = y.assign(m=y[c] * y.q).groupby(["i", "t"])
            return grade(h.m.sum() / h.q.sum())
        cheio = media("preco_cheio") if self.tem_cheio else _regular(preco)
        self.cheio = np.fmax(_vizinho(cheio), np.nan_to_num(preco))
        with np.errstate(all="ignore"):
            d = np.where(np.isnan(preco), 0, 1 - preco / self.cheio)
        d = np.clip(np.nan_to_num(d), 0, .9)
        if self.tem_custo:
            self.custo = _vizinho(media("custo"))
            self.custo = np.where(np.isnan(self.custo), self.cheio * (1 - margem), self.custo)
        else:
            self.custo = self.cheio * (1 - margem)
        self.preco = np.where(np.isnan(preco), self.cheio, preco)
        cod = lambda c: np.unique(c, return_inverse=True)[1].ravel()
        self.series, self.semanas = s, sems
        self.painel = Painel(self.q, np.where(viva, d, 0), cod(s.produto), cod(s.categoria), np.zeros(len(s), int))


def _preenche_zero(q: np.ndarray) -> np.ndarray:
    """Falta de até 2 semanas seguidas vira venda zero; faltas maiores são tratadas como produto fora de linha."""
    q = q.copy()
    for l in q:
        ok = np.nonzero(~np.isnan(l))[0]
        for a, b in zip(ok[:-1], ok[1:]):
            if 1 < b - a <= 3:
                l[a + 1:b] = 0
    return q


def _vizinho(m: np.ndarray) -> np.ndarray:
    return pd.DataFrame(m.T).ffill().bfill().to_numpy().T
