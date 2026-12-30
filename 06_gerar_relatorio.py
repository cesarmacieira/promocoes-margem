"""ETAPA 6 - Monta as figuras, o relatório técnico (Word e PDF) e o README, a partir de documentacao/conteudo.py.

Apresentação com base nas normas ABNT NBR 10719, 6023, 6024, 6027, 6028, 10520 e 14724. O PDF e o sumário com
números de página são feitos pelo Microsoft Word, que precisa estar instalado (Windows).
"""
from __future__ import annotations

import io
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH as AL, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from documentacao import conteudo as D
from documentacao.figuras import gerar as gerar_figuras

PASTA = D.RAIZ / "documentacao"
UTIL = 16.0     # largura útil em cm: A4 com margens de 3 e 2 cm


def estilos(doc) -> None:
    s = doc.styles
    n = s["Normal"]
    n.font.name, n.font.size = "Arial", Pt(12)
    n.element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
    n.paragraph_format.line_spacing, n.paragraph_format.space_after, n.paragraph_format.space_before = 1.5, Pt(0), Pt(0)
    for nome, negrito, caixa in (("Heading 1", True, True), ("Heading 2", True, False)):
        h = s[nome]
        h.font.name, h.font.size, h.font.bold, h.font.all_caps, h.font.color.rgb = "Arial", Pt(12), negrito, caixa, RGBColor(0, 0, 0)
        h.element.rPr.rFonts.set(qn("w:asciiTheme"), "")
        for a in list(h.element.rPr.rFonts.attrib):
            if "Theme" in a:
                del h.element.rPr.rFonts.attrib[a]
        h.paragraph_format.space_before, h.paragraph_format.space_after, h.paragraph_format.line_spacing = Pt(18 if nome != "Heading 1" else 0), Pt(18), 1.5
        h.paragraph_format.keep_with_next = True
    c = s["Caption"]
    c.font.name, c.font.size, c.font.bold, c.font.italic, c.font.color.rgb = "Arial", Pt(10), False, False, RGBColor(0, 0, 0)
    c.paragraph_format.line_spacing, c.paragraph_format.space_before, c.paragraph_format.space_after = 1.0, Pt(12), Pt(4)
    c.paragraph_format.keep_with_next, c.paragraph_format.alignment = True, AL.CENTER
    for nome, tam, antes, depois in (("Fonte", 10, 3, 14), ("Celula", 9, 1, 1), ("Codigo", 10, 0, 0), ("Referencia", 12, 0, 12), ("Titulo sem indice", 12, 0, 18)):
        e = s.add_style(nome, WD_STYLE_TYPE.PARAGRAPH)
        e.base_style, e.font.size = n, Pt(tam)
        e.paragraph_format.line_spacing, e.paragraph_format.space_before, e.paragraph_format.space_after = 1.0, Pt(antes), Pt(depois)
    s["Codigo"].font.name = "Consolas"
    s["Codigo"].paragraph_format.left_indent = Cm(1.25)
    s["Titulo sem indice"].font.bold = True
    s["Titulo sem indice"].paragraph_format.alignment = AL.CENTER
    for i in (1, 2):
        t = s.add_style(f"TOC {i}", WD_STYLE_TYPE.PARAGRAPH) if f"TOC {i}" not in [x.name for x in s] else s[f"TOC {i}"]
        t.base_style, t.font.bold, t.font.all_caps = n, i == 1, i == 1
        t.paragraph_format.line_spacing = 1.2
        t.paragraph_format.tab_stops.add_tab_stop(Cm(1.25))
        t.paragraph_format.tab_stops.add_tab_stop(Cm(UTIL), WD_TAB_ALIGNMENT.RIGHT, 1)


def corrido(p, texto: str, tam: float | None = None):
    """Escreve texto com **negrito**, *itálico* e `código`."""
    for parte in re.split(r"(\*\*.+?\*\*|\*.+?\*|`.+?`)", D.texto(texto)):
        if not parte:
            continue
        marca = next((m for m in ("**", "*", "`") if parte.startswith(m) and parte.endswith(m) and len(parte) > 2 * len(m)), "")
        r = p.add_run(parte[len(marca):len(parte) - len(marca)] if marca else parte)
        r.bold, r.italic = marca == "**" or None, marca == "*" or None
        if marca == "`":
            r.font.name = "Consolas"
            r.font.size = Pt((tam or 12) - 1)
    return p


def campo(p, codigo: str, provisorio: str = "1") -> None:
    for tipo, txt in (("begin", None), (None, codigo), ("separate", None), ("t", provisorio), ("end", None)):
        r = p.add_run()
        if tipo in ("begin", "separate", "end"):
            e = OxmlElement("w:fldChar")
            e.set(qn("w:fldCharType"), tipo)
        elif tipo == "t":
            e = OxmlElement("w:t")
            e.text = txt
        else:
            e = OxmlElement("w:instrText")
            e.set(qn("xml:space"), "preserve")
            e.text = txt
        r._r.append(e)


def borda(el, **lados) -> None:
    b = OxmlElement("w:tblBorders" if el.tag.endswith("tblPr") else "w:tcBorders")
    for lado, tam in lados.items():
        x = OxmlElement(f"w:{lado}")
        for k, v in (("val", "single" if tam else "nil"), ("sz", str(tam)), ("space", "0"), ("color", "000000")):
            x.set(qn(f"w:{k}"), v)
        b.append(x)
    el.append(b)


def tabela(doc, bloco) -> None:
    """Quadro: texto, com bordas fechadas. Tabela: números, sem bordas laterais nem linhas internas."""
    tipo, _, titulo, cab, linhas, fonte = bloco
    legenda(doc, tipo.capitalize(), titulo)
    t = doc.add_table(rows=1 + len(linhas), cols=len(cab))
    t.alignment, t.autofit = WD_TABLE_ALIGNMENT.CENTER, False
    quadro = tipo == "quadro"
    borda(t._tbl.tblPr, top=8, bottom=8, left=4 if quadro else 0, right=4 if quadro else 0, insideH=4 if quadro else 0, insideV=4 if quadro else 0)
    maior = [max(len(w) for l in [cab, *linhas] for w in l[j].replace("`", "").split()) for j in range(len(cab))]
    media = [sum(len(l[j]) for l in linhas) / len(linhas) for j in range(len(cab))]
    peso = [max(1.2 * a, min(m, 45), 9) for a, m in zip(maior, media)]
    larg = [UTIL * p / sum(peso) for p in peso]
    for i, linha in enumerate([cab, *linhas]):
        tr = t.rows[i]._tr.get_or_add_trPr()
        for marca in ("w:cantSplit", *(("w:tblHeader",) if i == 0 else ())):
            tr.append(OxmlElement(marca))
        for j, v in enumerate(linha):
            c = t.cell(i, j)
            c.width = Cm(larg[j])
            p = c.paragraphs[0]
            p.style = "Celula"
            corrido(p, v, 9)
            p.paragraph_format.keep_with_next = True if len(linhas) <= 14 else None
            p.alignment = AL.CENTER if (not quadro and j > 0) or i == 0 else AL.LEFT
            if i == 0:
                for r in p.runs:
                    r.bold = True
                if not quadro:
                    borda(c._tc.get_or_add_tcPr(), bottom=6)
    corrido(doc.add_paragraph(style="Fonte"), "Fonte: " + fonte, 10)


def legenda(doc, tipo: str, titulo: str) -> None:
    p = doc.add_paragraph(style="Caption")
    p.add_run(f"{tipo} ")
    campo(p, f"SEQ {tipo} \\* ARABIC")
    p.add_run(f" – {titulo}")


def equacao(doc, chave: str, formula: str) -> None:
    fig = plt.figure(figsize=(0.1, 0.1))
    with matplotlib.rc_context({"mathtext.fontset": "cm"}):
        fig.text(0, 0, f"${formula}$", fontsize=13)
        img = io.BytesIO()
        fig.savefig(img, dpi=400, bbox_inches="tight", pad_inches=0.04, facecolor="white")
    plt.close(fig)
    img.seek(0)
    p = doc.add_paragraph()
    p.paragraph_format.tab_stops.add_tab_stop(Cm(UTIL / 2), WD_TAB_ALIGNMENT.CENTER)
    p.paragraph_format.tab_stops.add_tab_stop(Cm(UTIL), WD_TAB_ALIGNMENT.RIGHT)
    p.paragraph_format.line_spacing, p.paragraph_format.space_before, p.paragraph_format.space_after = 1.0, Pt(10), Pt(10)
    p.add_run("\t")
    p.add_run().add_picture(img)
    p.add_run(f"\t({D.NUMERO['E:' + chave]})")


def blocos(doc, lista: list, num: str) -> None:
    sub = 0
    for b in lista:
        if b[0] == "sub":
            sub += 1
            doc.add_paragraph(f"{num}.{sub} {b[1]}", style="Heading 2")
        elif b[0] == "p":
            p = corrido(doc.add_paragraph(), b[1])
            # endereço comprido não quebra bem em texto justificado
            p.alignment = AL.LEFT if "https://" in b[1] else AL.JUSTIFY
            # o parágrafo que continua a frase depois de uma equação não leva recuo
            p.paragraph_format.first_line_indent = Cm(0 if b[1].startswith("em que") else 1.25)
        elif b[0] == "lista":
            for i, item in enumerate(b[1]):
                p = corrido(doc.add_paragraph(), f"{chr(97 + i)})\t{item}{'.' if i == len(b[1]) - 1 else ';'}")
                p.alignment = AL.JUSTIFY
                p.paragraph_format.left_indent, p.paragraph_format.first_line_indent = Cm(1.9), Cm(-0.65)
        elif b[0] in ("tabela", "quadro"):
            tabela(doc, b)
        elif b[0] == "figura":
            legenda(doc, "Figura", b[2])
            p = doc.add_paragraph()
            p.alignment, p.paragraph_format.line_spacing, p.paragraph_format.keep_with_next = AL.CENTER, 1.0, True
            foto = p.add_run().add_picture(str(D.FIGURAS / b[3]), width=Cm(15))
            foto._inline.docPr.set("descr", b[2])
            corrido(doc.add_paragraph(style="Fonte"), "Fonte: " + b[4], 10)
        elif b[0] == "eq":
            equacao(doc, b[1], b[2])
        elif b[0] == "codigo":
            for i, linha in enumerate(b[1].split("\n")):
                p = doc.add_paragraph(linha, style="Codigo")
                p.paragraph_format.space_before = Pt(8 if i == 0 else 0)
            p.paragraph_format.space_after = Pt(10)


def pagina(sec) -> None:
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin, sec.top_margin, sec.right_margin, sec.bottom_margin = Cm(3), Cm(3), Cm(2), Cm(2)
    sec.header_distance = Cm(2)


def centro(doc, texto: str, antes: float = 0, negrito: bool = False, tam: int = 12) -> None:
    p = doc.add_paragraph()
    p.alignment, p.paragraph_format.space_before = AL.CENTER, Pt(antes)
    r = p.add_run(texto)
    r.bold, r.font.size = negrito, Pt(tam)


def montar() -> Document:
    doc = Document()
    estilos(doc)
    cp = doc.core_properties
    cp.author = cp.last_modified_by = D.AUTOR
    cp.title, cp.subject, cp.comments, cp.keywords, cp.language = D.TITULO, "Relatório técnico", "", D.PALAVRAS.rstrip("."), "pt-BR"
    lang = OxmlElement("w:lang")
    lang.set(qn("w:val"), "pt-BR")
    doc.styles["Normal"].element.rPr.append(lang)
    pagina(doc.sections[0])
    # Capa e folha de rosto
    centro(doc, D.AUTOR.upper(), 0)
    centro(doc, D.TITULO.upper(), 210, True, 14)
    centro(doc, "Relatório técnico", 18)
    centro(doc, D.ANO, 345)
    rosto = doc.add_section(WD_SECTION.NEW_PAGE)
    pagina(rosto)
    num = OxmlElement("w:pgNumType")
    num.set(qn("w:start"), "1")
    rosto._sectPr.append(num)
    centro(doc, D.AUTOR.upper(), 0)
    centro(doc, D.TITULO.upper(), 180, True, 14)
    p = doc.add_paragraph(D.OBJETIVO)
    p.paragraph_format.left_indent, p.paragraph_format.space_before, p.paragraph_format.line_spacing, p.alignment = Cm(8), Pt(60), 1.0, AL.JUSTIFY
    centro(doc, D.ANO, 305)

    def novo(titulo: str, estilo: str = "Titulo sem indice"):
        p = doc.add_paragraph(titulo, style=estilo)
        p.paragraph_format.page_break_before = True
        return p

    novo("RESUMO")
    p = doc.add_paragraph(D.RESUMO)
    p.alignment = AL.JUSTIFY
    p = corrido(doc.add_paragraph(), f"**Palavras-chave**: {D.PALAVRAS}")
    p.paragraph_format.space_before = Pt(18)
    for titulo, tipo in (("LISTA DE FIGURAS", "Figura"), ("LISTA DE QUADROS", "Quadro"), ("LISTA DE TABELAS", "Tabela")):
        novo(titulo)
        campo(doc.add_paragraph(), f'TOC \\h \\z \\c "{tipo}"', "")
    novo("LISTA DE ABREVIATURAS E SIGLAS")
    for s, d in D.SIGLAS:
        p = doc.add_paragraph(f"{s}\t{d}")
        p.paragraph_format.tab_stops.add_tab_stop(Cm(3))
        p.paragraph_format.left_indent, p.paragraph_format.first_line_indent = Cm(3), Cm(-3)
    novo("SUMÁRIO")
    campo(doc.add_paragraph(), 'TOC \\o "1-2" \\h \\z', "")

    corpo = doc.add_section(WD_SECTION.NEW_PAGE)
    pagina(corpo)
    for x in corpo._sectPr.findall(qn("w:pgNumType")):
        corpo._sectPr.remove(x)
    corpo.header.is_linked_to_previous = False
    h = corpo.header.paragraphs[0]
    h.alignment = AL.RIGHT
    campo(h, "PAGE")
    for r in h.runs:
        r.font.size = Pt(10)
    for i, (titulo, lista) in enumerate(D.SECOES, 1):
        p = doc.add_paragraph(f"{i} {titulo}", style="Heading 1")
        p.paragraph_format.page_break_before = i > 1
        blocos(doc, lista, str(i))
    p = novo("Referências", "Heading 1")
    p.alignment = AL.CENTER
    for r in D.REFERENCIAS:
        corrido(doc.add_paragraph(style="Referencia"), r)
    for i, (titulo, lista) in enumerate(D.APENDICES):
        p = novo(f"Apêndice {chr(65 + i)} – {titulo}", "Heading 1")
        p.alignment = AL.CENTER
        blocos(doc, lista, chr(65 + i))
    return doc


def fechar_no_word(docx, pdf) -> int:
    """Atualiza sumário e listas e grava o PDF, em uma janela própria do Word."""
    import win32com.client as w
    app = w.DispatchEx("Word.Application")
    try:
        app.Visible, app.DisplayAlerts = False, 0
        d = app.Documents.Open(str(docx))
        for _ in range(2):
            d.Fields.Update()
            for lista in (d.TablesOfContents, d.TablesOfFigures):
                for k in range(1, lista.Count + 1):
                    lista(k).Update()
        d.Save()
        d.ExportAsFixedFormat(str(pdf), 17, False, 0, 0, 1, 1, 0, True, True, 1)
        paginas = d.ComputeStatistics(2)
        d.Close(False)
        return paginas
    finally:
        app.Quit()


def readme() -> str:
    """O mesmo texto do relatório, em Markdown, com o resumo de uso no começo."""
    def linhas(blocos: list, num: str):
        sub = 0
        for b in blocos:
            if b[0] == "sub":
                sub += 1
                yield f"### {num}.{sub} {b[1]}"
            elif b[0] == "p":
                yield D.texto(b[1])
            elif b[0] == "lista":
                yield "\n".join(f"- {chr(97 + i)}) {D.texto(t)}{'.' if i == len(b[1]) - 1 else ';'}" for i, t in enumerate(b[1]))
            elif b[0] in ("tabela", "quadro"):
                tipo = b[0].capitalize()
                corpo = [b[3], ["---"] * len(b[3]), *b[4]]
                yield f"**{tipo} {D.NUMERO[tipo[0] + ':' + b[1]]} – {b[2]}**"
                yield "\n".join("| " + " | ".join(l) + " |" for l in corpo)
                yield f"Fonte: {b[5]}"
            elif b[0] == "figura":
                yield f"**Figura {D.NUMERO['F:' + b[1]]} – {b[2]}**"
                yield f"![{b[2]}](documentacao/figuras/{b[3]})"
                yield f"Fonte: {b[4]}"
            elif b[0] == "eq":
                yield f"$$ {b[2]} \\qquad ({D.NUMERO['E:' + b[1]]}) $$"
            elif b[0] == "codigo":
                yield f"```powershell\n{b[1]}\n```"

    partes = [f"# {D.TITULO}", f"{D.AUTOR}, {D.ANO}", f"**Aplicativo:** {D.APP}  \n**Relatório técnico:** [PDF](documentacao/relatorio_tecnico.pdf) e [Word](documentacao/relatorio_tecnico.docx)",
              "## Resumo", D.RESUMO, f"**Palavras-chave:** {D.PALAVRAS}", "## Sumário",
              "\n".join([f"{i}. {t}" for i, (t, _) in enumerate(D.SECOES, 1)] + ["", "Referências, " + " e ".join(f"Apêndice {chr(65 + i)}" for i in range(len(D.APENDICES))) + " e Licenças"])]
    for i, (t, b) in enumerate(D.SECOES, 1):
        partes += [f"## {i} {t}", *linhas(b, str(i))]
    partes += ["## Referências", *D.REFERENCIAS]
    for i, (t, b) in enumerate(D.APENDICES):
        partes += [f"## Apêndice {chr(65 + i)} – {t}", *linhas(b, chr(65 + i))]
    partes += ["## Licenças", "Os arquivos de `dados_app/` derivam da FreshRetailNet-LT, da Dingdong, publicada sob a licença [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/legalcode.pt). No arquivo de exemplo, as vendas foram somadas por produto e dia, e os preços e custos são simulados. "
               "A Complete Journey, usada só no treino, foi publicada sob a licença [CC0](https://creativecommons.org/publicdomain/zero/1.0/deed.pt-br)."]
    return "\n\n".join(partes) + "\n"


def main() -> None:
    gerar_figuras()
    (D.RAIZ / "README.md").write_text(readme(), encoding="utf-8")
    docx, pdf = PASTA / "relatorio_tecnico.docx", PASTA / "relatorio_tecnico.pdf"
    montar().save(docx)
    print("páginas:", fechar_no_word(docx, pdf))


if __name__ == "__main__":
    main()
