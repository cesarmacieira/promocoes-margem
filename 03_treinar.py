"""ETAPA 3 - Treina a rede neural na placa de vídeo e guarda as previsões feitas para produtos fora do treino.

python 03_treinar.py val      treino até set/2024, mede out a dez/2024 (escolhas e faixas)
python 03_treinar.py teste    treino até dez/2024, mede jan a jul/2025 (medição final)
python 03_treinar.py final    treino com toda a base, menos os produtos do exemplo; grava modelos/rede_*.onnx
Com "arvores" no fim, treina as árvores de decisão em vez da rede (sem placa de vídeo).
Um segundo argumento, como 01, limita os grupos de produtos (val e teste) ou as sementes (final).
"""
import sys
import time

import numpy as np

import config as C
from promo import treino as T


def medicao(B, pv, fase):
    """Os mesmos casos para todos os modelos: esc e rea na base principal, eesc e erea na segunda."""
    from promo.rede import nivel_base
    ini, fim = B.fases[fase]
    todos, eua = np.ones(len(B.grupo), bool), np.ones(len(B.grupo_eua), bool)
    rng, r, base1 = np.random.default_rng(11), {}, pv
    casos = (("esc", base1, T.escondidas(base1, todos, ini, fim, 6, rng), False), ("rea", base1, T.reais(base1, todos, ini, fim), True),
             ("eesc", B.eua, T.escondidas(B.eua, eua, 8, 52, 30, rng), False), ("erea", B.eua, T.reais(B.eua, eua, 12, 52), True))
    for nome, pv, (i, a, b), frente in casos:
        base, n = nivel_base(pv, i, a, b, np.full(len(i), frente))
        # os dois modos precisam de pelo menos 3 semanas sem desconto por perto, como no aplicativo
        k = ~np.isnan(base) & (n >= 3)
        i, a, b = i[k], a[k], b[k]
        m8 = pv.bruto.antes(i, a, 8)
        r[nome] = dict(i=i, a=a, b=b, q=T.venda(pv, i, a, b), base=base[k], media8=np.where(np.isnan(m8), base[k], m8) * (b - a), cv=(pv.ajust_f if frente else pv.ajust).cv(i, a, 26),
                       d=np.array([pv.d[s, x:y].mean() for s, x, y in zip(i, a, b)]))
    return r


def por_grupos(fase: str, grupos) -> None:
    B = T.Base()
    ini, fim = B.fases[fase]
    pt, pv = B.painel(ini), B.painel(fim)
    M = medicao(B, pv, fase)
    placas = {False: T.NaPlaca(pv), True: T.NaPlaca(B.eua)}
    for g in grupos:
        t0 = time.time()
        m = T.treinar([(pt, B.grupo != g), (B.eua, B.grupo_eua != g)], C.EPOCAS, g)
        S = {}
        for nome, x in M.items():
            e, frente = nome[0] == "e" and nome != "esc", nome.endswith("rea")
            p, placa = (B.eua if e else pv), placas[e]
            k = (B.grupo_eua if e else B.grupo)[x["i"]] == g
            i, a, b = x["i"][k], x["a"][k], x["b"][k]
            S[nome + "_k"], S[nome + "_f"] = np.nonzero(k)[0], T.prever(m, p, i, a, b, frente, placa=placa)[0]
            if frente:      # venda sem o desconto nas promoções reais, vendo antes e depois
                S[nome + "_q0"] = T.prever(m, p, i, a, b, False, zerar=True, placa=placa)[0]
        import torch
        (C.PROC / "redes").mkdir(exist_ok=True)
        torch.save(m.state_dict(), C.PROC / "redes" / f"{fase}_{g}.pt")
        np.savez(C.PROC / f"prev_{fase}_{g}.npz", **S)
        np.savez(C.PROC / f"casos_{fase}.npz", **{f"{n}_{c}": v for n, x in M.items() for c, v in x.items()})
        err = lambda n: 100 * np.abs(S[n + "_f"] - M[n]["q"][S[n + "_k"]]).sum() / M[n]["q"][S[n + "_k"]].sum()
        print(f"{fase} grupo {g}: sem desconto {err('esc'):.1f}%, campanha {err('rea'):.1f}%; segunda base: {err('eesc'):.1f}% e {err('erea'):.1f}%, {time.time() - t0:.0f}s", flush=True)


def casos_arvores(p, usa, eua, usa_e, frente: bool, rng):
    r = []
    for q, u in ((p, usa), (eua, usa_e)):
        fim = q.q.shape[1]
        if frente:
            r.append((q, tuple(np.concatenate(x) for x in zip(T.reais(q, u, 0, fim), T.escondidas(q, u, 0, fim, 20, rng)))))
        else:
            r.append((q, T.escondidas(q, u, 0, fim, 80, rng)))
    return r, frente


def arvores(fase: str, grupos) -> None:
    """A mesma separação por grupos, com as árvores de decisão."""
    from promo import arvores as Ar
    from promo.atributos import Resposta
    B = T.Base()
    ini, fim = B.fases[fase]
    pt, pv = B.painel(ini), B.painel(fim)
    M, res = medicao(B, pv, fase), {False: Resposta(pv), True: Resposta(B.eua)}
    for g in grupos:
        t0, rng, usa, usa_e = time.time(), np.random.default_rng(g), B.grupo != g, B.grupo_eua != g
        ma, mb = Ar.ajustar(*casos_arvores(pt, usa, B.eua, usa_e, False, rng), g), Ar.ajustar(*casos_arvores(pt, usa, B.eua, usa_e, True, rng), g)
        S = {}
        for nome, x in M.items():
            e, frente = nome[0] == "e" and nome != "esc", nome.endswith("rea")
            p = B.eua if e else pv
            k = np.nonzero((B.grupo_eua if e else B.grupo)[x["i"]] == g)[0]
            c = x["i"][k], x["a"][k], x["b"][k]
            S[nome + "_k"], S[nome + "_f"] = k, Ar.prever(mb if frente else ma, p, *c, frente, res[e] if frente else None)
            if frente:
                S[nome + "_q0"] = Ar.prever(ma, p, *c, False)
        np.savez(C.PROC / f"arv_{fase}_{g}.npz", **S)
        err = lambda n: 100 * np.abs(S[n + "_f"] - M[n]["q"][S[n + "_k"]]).sum() / M[n]["q"][S[n + "_k"]].sum()
        print(f"árvores {fase} grupo {g}: sem desconto {err('esc'):.1f}%, campanha {err('rea'):.1f}%; segunda base: {err('eesc'):.1f}% e {err('erea'):.1f}%, {time.time() - t0:.0f}s", flush=True)


def produtos_exemplo(z) -> np.ndarray:
    """Sorteio entre os produtos com histórico longo na cidade do exemplo."""
    n = (~np.isnan(z["Q"])).sum(1)
    k = (z["city"] == C.CIDADE_EXEMPLO) & (n >= 100) & ~np.isnan(z["Q"][:, -1])
    p, c = np.unique(z["prod"][k], return_counts=True)
    p = p[c >= C.LOJAS_EXEMPLO]
    return np.sort(np.random.default_rng(C.SEMENTE).choice(p, C.PRODUTOS_EXEMPLO, replace=False))


def arvores_final() -> None:
    from promo import arvores as Ar
    B = T.Base()
    p, rng = B.painel(B.T), np.random.default_rng(100)
    usa = ~np.isin(B.z["prod"], produtos_exemplo(B.z))
    todos = np.ones(len(B.grupo_eua), bool)
    C.MODELOS.mkdir(exist_ok=True)
    for nome, frente in (("sem_desconto", False), ("campanha", True)):
        Ar.ajustar(*casos_arvores(p, usa, B.eua, todos, frente, rng)).save_model(C.MODELOS / f"arvores_{nome}.txt")


def final(sementes) -> None:
    import torch
    B = T.Base()
    p = B.painel(B.T)
    usa = ~np.isin(B.z["prod"], produtos_exemplo(B.z))
    C.MODELOS.mkdir(exist_ok=True)
    for s in sementes:
        t0 = time.time()
        m = T.treinar([(p, usa), (B.eua, np.ones(len(B.grupo_eua), bool))], C.EPOCAS, 100 + s).cpu()
        torch.backends.mha.set_fastpath_enabled(False)
        torch.onnx.export(m, (torch.zeros(2, 64, 15),), str(C.MODELOS / f"rede_{s}.onnx"), input_names=["x"], output_names=["y"], dynamic_axes={"x": {0: "n"}, "y": {0: "n"}}, dynamo=False, opset_version=17)
        print(f"final {s}: {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    fase, arv = sys.argv[1], "arvores" in sys.argv
    num = [x for x in sys.argv[2:] if x.isdigit()]
    quais = [int(c) for c in num[0]] if num else range(3 if fase == "final" else C.GRUPOS)
    if fase == "final":
        arvores_final() if arv else final(quais)
    else:
        (arvores if arv else por_grupos)(fase, quais)
