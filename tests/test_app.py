from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from comum import EXEMPLO, ler

RAIZ = Path(__file__).parents[1]


def abrir(pagina: str = "", **estado) -> AppTest:
    app = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=120)
    for k, v in estado.items():
        app.session_state[k] = v
    app.run()
    if pagina:
        app.switch_page(f"paginas/{pagina}.py").run()
    assert not app.exception
    return app


def com_exemplo(tirar=()) -> AppTest:
    df = ler(EXEMPLO.name, EXEMPLO.read_bytes()).drop(columns=list(tirar))
    app = abrir(arquivo={"nome": EXEMPLO.name, "df": df})
    next(b for b in app.button if b.label == "Fazer a conta").click().run()
    assert not app.exception
    return app


def campo(lista, rotulo):
    return next(x for x in lista if x.label.startswith(rotulo))


def test_conta_do_exemplo_e_filtros():
    app = com_exemplo()
    assert app.session_state["conta"]["avisos"]["achadas"] > 100
    for op in campo(app.selectbox, "Mostrar").options:
        campo(app.selectbox, "Mostrar").select(op).run()
        assert not app.exception, op
    campo(app.number_input, "Parte do desconto").set_value(50.0).run()
    assert not app.exception


@pytest.mark.parametrize("tirar", [["Custo por unidade"], ["Preço sem desconto"], ["Custo por unidade", "Preço sem desconto", "Categoria"]])
def test_conta_sem_as_colunas_opcionais(tirar):
    app = com_exemplo(tirar)
    assert len(app.session_state["conta"]["r"]) > 50


def test_simulador_em_todos_os_produtos():
    app = abrir("simular")
    for p in campo(app.selectbox, "Produto").options:
        campo(app.selectbox, "Produto").select(p).run()
        assert not app.exception, p


def test_simulador_nos_extremos():
    app = abrir("simular")
    for desc, sem, verba in ((1, 1, 0), (60, 8, 0), (60, 8, 100), (33, 3, 50)):
        campo(app.number_input, "Desconto").set_value(desc)
        campo(app.number_input, "Duração").set_value(sem)
        campo(app.number_input, "Parte paga").set_value(verba).run()
        assert not app.exception, (desc, sem, verba)
    campo(app.number_input, "Custo").set_value(0.0)
    campo(app.number_input, "Gasto").set_value(500.0).run()
    assert not app.exception


def test_demais_paginas():
    abrir("resultados")
    abrir("como_funciona")
    app = abrir("documentacao")
    for secao in app.radio[0].options:
        app.radio[0].set_value(secao).run()
        assert not app.exception, secao
