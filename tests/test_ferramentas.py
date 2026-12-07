"""Testes das ferramentas do agente (usam o banco fictício)."""
import json

import pytest

from delivery_trust import banco
from delivery_trust.config import DATA_REFERENCIA
from delivery_trust.ferramentas import DEFINICOES, Ferramentas


@pytest.fixture(scope="module")
def con():
    import subprocess, sys
    from pathlib import Path
    raiz = Path(__file__).resolve().parents[1]
    subprocess.run([sys.executable, str(raiz / "data" / "synthetic" / "gerar_banco.py")], check=True,
                   capture_output=True)
    conexao = banco.conectar()
    yield conexao
    conexao.close()  # no Windows, um banco aberto não pode ser apagado e recriado pelo próximo teste


def ferr(con, cliente):
    return Ferramentas(con, cliente, DATA_REFERENCIA)


def rodar(con, cliente, nome, **args):
    return ferr(con, cliente).executar(nome, json.dumps(args))


def test_definicoes_tem_as_6_ferramentas():
    nomes = {d["function"]["name"] for d in DEFINICOES}
    assert nomes == {"consultar_pedido", "conferir_total", "verificar_clube", "verificar_cupom",
                     "verificar_reembolso", "consultar_politica"}


def test_nao_ve_pedido_de_outro_cliente(con):
    # P05 é da Ana (C01). O Bruno (C02) não pode ver, nem que o LLM peça.
    assert "erro" in rodar(con, "C02", "consultar_pedido", pedido_id="P05")
    assert "erro" in rodar(con, "C02", "conferir_total", pedido_id="P05")


def test_consultar_pedido_traz_linha_do_tempo(con):
    r = rodar(con, "C02", "consultar_pedido", pedido_id="P03")
    assert [e["etapa"] for e in r["linha_do_tempo_preco"]] == ["cardapio", "carrinho", "checkout", "cobrado"]
    assert r["total_cobrado"] == "R$ 48,98"


def test_clube_elegivel_com_frete_cobrado_e_divergencia(con):
    r = rodar(con, "C04", "verificar_clube", pedido_id="P06")
    assert r["status"] == "elegivel" and r["divergencia"] is True


def test_clube_abaixo_do_minimo_nao_e_divergencia(con):
    r = rodar(con, "C01", "verificar_clube", pedido_id="P04")
    assert r["status"] == "nao_elegivel" and r["divergencia"] is False


def test_cupom_valido_nao_aplicado_e_divergencia(con):
    r = rodar(con, "C02", "verificar_cupom", pedido_id="P10")
    assert r["divergencia"] is True and r["desconto_esperado"] == "R$ 8,00"


def test_reembolso_atrasado(con):
    r = rodar(con, "C02", "verificar_reembolso", pedido_id="P12")
    assert r["status"] == "atrasado" and r["dias_decorridos"] == 12 and r["divergencia"] is True


def test_politica_depende_da_data(con):
    assert rodar(con, "C01", "consultar_politica", tema="clube", data="2026-10-15")["versao"] == "v1"
    assert rodar(con, "C01", "consultar_politica", tema="clube", data="2026-11-05")["versao"] == "v2"


def test_erros_nao_quebram(con):
    assert "erro" in ferr(con, "C02").executar("apagar_banco", "{}")
    assert "erro" in ferr(con, "C02").executar("consultar_pedido", "isto não é json")
    assert "erro" in ferr(con, "C02").executar("consultar_pedido", json.dumps({"x": 1}))
