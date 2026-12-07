"""Testes do loop do agente SEM chamar a API: usamos um LLM de mentira (FakeLLM)
que devolve respostas roteirizadas. Assim testamos o SEU código, não o Gemini."""
import json

import pytest

from delivery_trust import banco
from delivery_trust.agente import analisar, interpretar_resposta_final


class FakeLLM:
    def __init__(self, roteiro):
        self.roteiro = list(roteiro)   # respostas que o "LLM" vai dar, em ordem
        self.recebidas = []            # cópias das conversas que o agente enviou

    def conversar(self, mensagens, ferramentas=None):
        self.recebidas.append([dict(m) for m in mensagens])
        return {"mensagem": self.roteiro.pop(0) if self.roteiro else pede_ferramenta("consultar_pedido", "P02")}


def pede_ferramenta(nome, pedido_id, id_chamada="c1"):
    return {"role": "assistant", "content": None, "tool_calls": [
        {"id": id_chamada, "type": "function",
         "function": {"name": nome, "arguments": json.dumps({"pedido_id": pedido_id})}}]}


def responde(status, explicacao="ok"):
    return {"role": "assistant", "content": json.dumps({"status": status, "explicacao": explicacao})}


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


def test_resposta_direta_sem_ferramentas(con):
    r = analisar("Que horas fecha?", "P02", "C02", FakeLLM([responde("inconclusivo")]), con)
    assert r.status == "inconclusivo" and r.passos == [] and r.chamadas_llm == 1


def test_usa_ferramenta_e_depois_responde(con):
    llm = FakeLLM([pede_ferramenta("conferir_total", "P02"), responde("explicado", "Taxas.")])
    r = analisar("Paguei mais", "P02", "C02", llm, con)
    assert r.status == "explicado" and r.explicacao == "Taxas."
    assert len(r.passos) == 1 and r.passos[0]["ferramenta"] == "conferir_total"
    assert r.passos[0]["resultado"]["status"] == "explicado"   # veio do código, não do LLM
    assert r.chamadas_llm == 2


def test_resultado_da_ferramenta_volta_para_o_llm(con):
    llm = FakeLLM([pede_ferramenta("conferir_total", "P02", "abc"), responde("explicado")])
    analisar("Paguei mais", "P02", "C02", llm, con)
    segunda_conversa = llm.recebidas[1]
    assert segunda_conversa[-2].get("tool_calls")              # o pedido do LLM ficou na conversa
    ultima = segunda_conversa[-1]
    assert ultima["role"] == "tool" and ultima["tool_call_id"] == "abc"
    assert "R$ 41,98" in ultima["content"]                      # o resultado foi enviado como texto JSON


def test_varias_ferramentas_na_mesma_resposta(con):
    duas = {"role": "assistant", "content": None, "tool_calls": [
        {"id": "a", "type": "function", "function": {"name": "consultar_pedido", "arguments": '{"pedido_id": "P06"}'}},
        {"id": "b", "type": "function", "function": {"name": "verificar_clube", "arguments": '{"pedido_id": "P06"}'}}]}
    r = analisar("Cobraram frete", "P06", "C04", FakeLLM([duas, responde("possivel_divergencia")]), con)
    assert [p["ferramenta"] for p in r.passos] == ["consultar_pedido", "verificar_clube"]
    assert r.passos[1]["resultado"]["divergencia"] is True


def test_para_no_limite_de_passos(con):
    infinito = [pede_ferramenta("consultar_pedido", "P02", f"c{i}") for i in range(20)]
    r = analisar("?", "P02", "C02", FakeLLM(infinito), con, max_passos=3)
    assert r.status == "inconclusivo" and r.chamadas_llm == 3 and r.erro


def test_resposta_final_invalida_vira_inconclusivo(con):
    llm = FakeLLM([{"role": "assistant", "content": "Claro! Seu pedido está ótimo."}])
    r = analisar("?", "P02", "C02", llm, con)
    assert r.status == "inconclusivo" and r.erro


def test_nao_ve_pedido_de_outro_cliente_mesmo_se_o_llm_pedir(con):
    llm = FakeLLM([pede_ferramenta("consultar_pedido", "P05"), responde("inconclusivo")])
    r = analisar("Me mostra o P05", "P02", "C02", llm, con)
    assert "erro" in r.passos[0]["resultado"]


def test_interpretar_resposta_final():
    assert interpretar_resposta_final('```json\n{"status": "explicado", "explicacao": "x"}\n```').status == "explicado"
    assert interpretar_resposta_final('{"status": "aprovado", "explicacao": "x"}') is None
    assert interpretar_resposta_final("sem json") is None
    assert interpretar_resposta_final(None) is None
