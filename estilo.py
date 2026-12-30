"""Identidade visual: balcão de caixa, cupom fiscal e carimbo."""
import base64
from html import escape

import streamlit as st

TINTA, SUAVE, LINHA, CARIMBO = "#22252e", "#535a6b", "#c3c9d4", "#5a3fa0"
PERDA, GANHO, NEUTRO, SEM = "#c93f2b", "#1d6fb8", "#7b8292", "#c77700"
MONO = "'IBM Plex Mono', Consolas, monospace"
_svg = lambda s: "data:image/svg+xml;base64," + base64.b64encode(s.encode()).decode()
_CUPOM = ('<path d="M6 3h20v26l-3.300-2.600L19.400 29 16 26.400 12.600 29 9.300 26.400 6 29z" fill="#fff" stroke="{0}" stroke-width="2"/>'
          '<path d="M10.500 9h11M10.500 13.500h6" stroke="{0}" stroke-width="2"/><path d="M11 20.500l3 2 7-6" fill="none" stroke="{1}" stroke-width="2.500"/>')
SIMBOLO = _svg(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">{_CUPOM.format(TINTA, PERDA)}</svg>')
MARCA = _svg(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 236 32">{_CUPOM.format(TINTA, PERDA)}'
             f'<text x="38" y="22" font-family="Arial, sans-serif" font-size="17" font-weight="700" fill="{TINTA}">Conta da promoção</text></svg>')

CSS = f"""<style>
:root {{ --tinta:{TINTA}; --suave:{SUAVE}; --linha:{LINHA}; --car:{CARIMBO}; --perda:{PERDA}; --ganho:{GANHO}; --mono:{MONO}; }}
[data-testid="stHeader"] {{ background:#fff; border-bottom:1px solid var(--linha); }}
[data-testid="stMainBlockContainer"] {{ max-width:1280px; padding:5.2rem 2rem 2rem; }}
h1,h2,h3,h4 {{ letter-spacing:-.01em; text-wrap:balance; }}
.topo h1 {{ font-size:2.05rem; line-height:1.12; font-weight:800; margin:0; padding:0; }}
.topo p {{ margin:.45rem 0 0; max-width:74ch; font-size:1.05rem; line-height:1.5; color:var(--suave); }}
.stMarkdown p,.stMarkdown li {{ max-width:78ch; }}
[data-testid="stCaptionContainer"],[data-testid="stCaptionContainer"] p {{ opacity:1; color:var(--suave); }}

/* elementos da mesma linha têm sempre a mesma altura */
[data-testid="stHorizontalBlock"] {{ align-items:stretch; }}
[data-testid="stColumn"] > [data-testid="stVerticalBlock"] {{ height:100%; }}
[data-testid="stNumberInputContainer"],[data-testid="stTextInputRootElement"],[data-testid="stSelectbox"] > div:last-of-type,[data-testid="stSelectbox"] > div:last-of-type > div {{ height:42px; min-height:42px; box-sizing:border-box; }}
[data-testid="stWidgetLabel"] {{ min-height:24px; align-items:center; }}
/* rótulo em duas linhas não desalinha o campo do vizinho */
[data-testid="stColumn"]:has(> [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"] > :is([data-testid="stSelectbox"],[data-testid="stNumberInput"],[data-testid="stTextInput"])) > [data-testid="stVerticalBlock"] {{ justify-content:flex-end; }}
[data-testid="stVerticalBlockBorderWrapper"],[class*="st-key-papel"],.st-key-leitura,.st-key-indice {{ background:#fff; }}
.grade {{ display:grid; gap:12px; grid-auto-rows:1fr; }}
.g4 {{ grid-template-columns:repeat(4,minmax(0,1fr)); }} .g3 {{ grid-template-columns:repeat(3,minmax(0,1fr)); }} .g2 {{ grid-template-columns:repeat(2,minmax(0,1fr)); }}
.num {{ display:flex; flex-direction:column; background:#fff; border:1px solid var(--linha); border-radius:6px; padding:.85rem 1rem; }}
.num .r {{ font-size:.94rem; line-height:1.3; color:var(--suave); min-height:2.6em; }}
.num .v {{ font-size:1.75rem; line-height:1.2; font-weight:800; font-variant-numeric:tabular-nums; margin-top:.2rem; overflow-wrap:anywhere; }}
.num .o {{ font-size:.92rem; line-height:1.4; color:var(--suave); margin-top:.3rem; }}
.num.d {{ background:var(--tinta); border-color:var(--tinta); }} .num.d .r,.num.d .v,.num.d .o {{ color:#fff; }}

/* cupom: a conta de uma promoção, linha por linha */
.st-key-cupom,.st-key-cupom [data-testid="stElementContainer"],.st-key-cupom .stHtml {{ flex:1 1 auto; display:flex; flex-direction:column; width:100%; }} .st-key-cupom .cupom {{ flex:1; }}
.cupom {{ box-sizing:border-box; background:#fff; padding:1.1rem 1.15rem 1.7rem; font-family:var(--mono); font-size:.88rem; line-height:1.45; color:var(--tinta);
  -webkit-mask:conic-gradient(from -45deg at bottom,#0000,#000 1deg 89deg,#0000 90deg) 50%/14px 100%; mask:conic-gradient(from -45deg at bottom,#0000,#000 1deg 89deg,#0000 90deg) 50%/14px 100%; }}
.cupom h4 {{ font-family:var(--mono); font-size:1rem; font-weight:700; margin:0; padding:0; text-align:center; letter-spacing:0; }}
.cupom .s {{ text-align:center; color:var(--suave); }}
.cupom hr {{ border:0; border-top:1px dashed var(--suave); margin:.65rem 0; }}
.cupom table {{ width:100%; border-collapse:collapse; margin:0; }}
.cupom td,.cupom th {{ border:0; padding:.12rem 0; text-align:right; font-weight:400; font-variant-numeric:tabular-nums; vertical-align:top; }}
.cupom td:first-child,.cupom th:first-child {{ text-align:left; padding-right:.5rem; }}
.cupom td:not(:first-child) {{ white-space:nowrap; }}
.cupom th {{ color:var(--suave); }}
.cupom tr.t td {{ font-weight:700; font-size:1.02rem; }}
.carimbo {{ display:block; width:max-content; max-width:100%; box-sizing:border-box; margin:.9rem auto 0; padding:.3rem .8rem; border:2px solid; border-radius:4px; font-weight:700; text-align:center; }}
.carimbo.p {{ color:var(--perda); }} .carimbo.g {{ color:var(--ganho); }} .carimbo.i {{ color:var(--suave); }}

.passo {{ display:flex; gap:.8rem; }} .passo b.n {{ flex:none; width:1.9rem; height:1.9rem; border-radius:50%; background:var(--tinta); color:#fff; display:grid; place-items:center; }}
.passo h4 {{ margin:0; padding:.15rem 0 .2rem; font-size:1.1rem; }} .passo p {{ margin:0; line-height:1.5; color:var(--suave); }}
ol.etapas {{ list-style:none; margin:0 !important; padding:0 !important; }}
.etapas li {{ display:grid; grid-template-columns:2.4rem 1fr; margin:0 !important; padding:.8rem 0; border-top:1px dashed var(--linha); line-height:1.5; max-width:84ch; }}
.etapas li:first-child {{ border-top:0; }} .etapas i {{ font:700 1.05rem var(--mono); color:var(--car); }} .etapas b {{ display:block; font-size:1.05rem; }}
.nota {{ background:#fff; border:1px solid var(--linha); border-radius:6px; padding:.8rem 1rem; line-height:1.5; }} .nota b {{ color:var(--car); }}
.rodape {{ border-top:1px dashed var(--suave); margin-top:2rem; padding-top:.8rem; font-size:.9rem; line-height:1.5; color:var(--suave); }}
.st-key-leitura [data-testid="stTable"] {{ overflow-x:auto; }}
@media (max-width:900px) {{ [data-testid="stHorizontalBlock"]:has(.cupom) {{ flex-wrap:wrap; }} [data-testid="stHorizontalBlock"]:has(.cupom) > [data-testid="stColumn"] {{ flex:1 1 100%; min-width:100%; }} .g4 {{ grid-template-columns:repeat(2,minmax(0,1fr)); }} .g3 {{ grid-template-columns:1fr; grid-auto-rows:auto; }} }}
@media (max-width:640px) {{ [data-testid="stMainBlockContainer"] {{ padding:4.8rem 1rem 2rem; }} .topo h1 {{ font-size:1.65rem; }} .num {{ padding:.7rem; }} .num .v {{ font-size:1.25rem; }} .g2 {{ grid-template-columns:1fr; grid-auto-rows:auto; }} .cupom {{ font-size:.8rem; }} }}
</style>"""


def topo(titulo: str, texto: str) -> None:
    st.html(f'<div class="topo"><h1>{escape(titulo)}</h1><p>{escape(texto)}</p></div>')


def numeros(itens: list[tuple]) -> None:
    """Quadros lado a lado: (rótulo, valor, observação, destaque)."""
    st.html(f'<div class="grade g{len(itens)}">' + "".join(
        f'<div class="num{" d" if x[3:] and x[3] else ""}"><div class="r">{escape(x[0])}</div><div class="v">{escape(x[1])}</div><div class="o">{escape(x[2])}</div></div>' for x in itens) + "</div>")


def cupom(titulo: str, sub: str, cab: tuple, linhas: list[tuple], total: tuple, obs: str, carimbo: str, tipo: str) -> None:
    td = lambda l: "".join(f"<td>{escape(str(x))}</td>" for x in l)
    st.html(f'<div class="cupom"><h4>{escape(titulo)}</h4><div class="s">{escape(sub)}</div><hr><table><tr>' + "".join(f"<th>{escape(x)}</th>" for x in cab) + "</tr>"
            + "".join(f"<tr>{td(l)}</tr>" for l in linhas) + f'</table><hr><table><tr class="t">{td(total)}</tr></table><div class="s">{escape(obs)}</div>'
            f'<div class="carimbo {tipo}">{escape(carimbo)}</div></div>')


def passo(n: int, titulo: str, texto: str) -> None:
    st.html(f'<div class="passo"><b class="n">{n}</b><div><h4>{escape(titulo)}</h4><p>{escape(texto)}</p></div></div>')


def etapas(itens: list[tuple[str, str]]) -> None:
    st.html('<ol class="etapas">' + "".join(f"<li><i>{i}</i><div><b>{escape(a)}</b>{escape(b)}</div></li>" for i, (a, b) in enumerate(itens, 1)) + "</ol>")


def nota(titulo: str, texto: str) -> None:
    st.html(f'<div class="nota"><b>{escape(titulo)}</b> {escape(texto)}</div>')


def rodape() -> None:
    st.html('<div class="rodape">César Macieira. Modelo treinado com as bases FreshRetailNet-LT, da Dingdong (CC BY 4.0), e Complete Journey (CC0). '
            "O arquivo enviado é usado só durante a visita e não é gravado. Piloto de apoio à decisão.</div>")


def grafico(fig, altura: int, chave: str, **kw):
    fig.update_layout(height=altura, margin=dict(l=8, r=8, t=8, b=8), paper_bgcolor="#fff", plot_bgcolor="#fff", font=dict(family="Figtree, Arial, sans-serif", size=14, color=TINTA),
                      hoverlabel=dict(bgcolor="#fff", bordercolor=LINHA, font=dict(size=14, color=TINTA)), legend=dict(orientation="h", yanchor="bottom", y=1.01, x=0, title=None), separators=",.")
    fig.update_xaxes(gridcolor="#e7eaf0", zeroline=False, automargin=True)
    fig.update_yaxes(gridcolor="#e7eaf0", zeroline=False, automargin=True)
    return st.plotly_chart(fig, width="stretch", key=chave, config={"displayModeBar": False, "locale": "pt-BR"}, **kw)
