"""Acesso ao banco: lê linhas do SQLite e devolve os modelos do domínio.

As regras (regras.py) não sabem que o banco existe. Essa separação é o que permite
testar as regras sem banco e trocar SQLite por Postgres no futuro sem mexer nelas.
"""
import json
import sqlite3
from datetime import date
from pathlib import Path

from delivery_trust.modelos import (
    AssinaturaClube, Cupom, EventoPreco, Item, Pedido, PoliticaClube, Reembolso,
)

CAMINHO_BANCO = Path(__file__).resolve().parents[2] / "data" / "synthetic" / "delivery.db"


def _data(texto: str | None) -> date | None:
    return date.fromisoformat(texto) if texto else None


def conectar(caminho: Path = CAMINHO_BANCO) -> sqlite3.Connection:
    con = sqlite3.connect(caminho)
    con.row_factory = sqlite3.Row  # permite acessar colunas pelo nome: linha["id"]
    return con


def buscar_pedido(con: sqlite3.Connection, pedido_id: str, cliente_id: str) -> Pedido | None:
    """Busca um pedido SÓ se ele pertence ao cliente da sessão.

    O cliente_id vem da sessão, nunca do LLM: assim ninguém consegue ver o pedido de outra pessoa,
    nem com prompt injection.
    """
    linha = con.execute("SELECT * FROM pedidos WHERE id = ? AND cliente_id = ?",
                        (pedido_id, cliente_id)).fetchone()
    if linha is None:
        return None
    itens = [Item(i["nome"], i["quantidade"], i["preco_unitario_centavos"], bool(i["entregue"]))
             for i in con.execute("SELECT * FROM itens_pedido WHERE pedido_id = ?", (pedido_id,))]
    eventos = [EventoPreco(e["etapa"], e["valor_centavos"])
               for e in con.execute("SELECT * FROM eventos_preco WHERE pedido_id = ? ORDER BY ordem",
                                    (pedido_id,))]
    return Pedido(linha["id"], linha["cliente_id"], linha["restaurante"], _data(linha["data"]),
                  linha["status"], itens, linha["taxa_entrega_centavos"], linha["taxa_servico_centavos"],
                  linha["desconto_centavos"], linha["cupom"], linha["total_cobrado_centavos"], eventos)


def buscar_assinatura(con: sqlite3.Connection, cliente_id: str) -> AssinaturaClube | None:
    a = con.execute("SELECT * FROM assinaturas_clube WHERE cliente_id = ?", (cliente_id,)).fetchone()
    return AssinaturaClube(a["cliente_id"], _data(a["inicio"]), _data(a["fim"])) if a else None


def buscar_politicas_clube(con: sqlite3.Connection) -> list[PoliticaClube]:
    return [PoliticaClube(p["versao"], _data(p["vigente_de"]), _data(p["vigente_ate"]),
                          json.loads(p["parametros"])["pedido_minimo_centavos"])
            for p in con.execute("SELECT * FROM politicas WHERE tema = 'clube'")]


def buscar_cupom(con: sqlite3.Connection, codigo: str | None) -> Cupom | None:
    c = con.execute("SELECT * FROM cupons WHERE codigo = ?", (codigo,)).fetchone() if codigo else None
    return Cupom(c["codigo"], c["tipo"], c["valor"], c["pedido_minimo_centavos"], _data(c["valido_de"]),
                 _data(c["valido_ate"]), c["desconto_maximo_centavos"]) if c else None


def buscar_reembolso(con: sqlite3.Connection, pedido_id: str) -> Reembolso | None:
    r = con.execute("SELECT * FROM reembolsos WHERE pedido_id = ?", (pedido_id,)).fetchone()
    return Reembolso(r["pedido_id"], _data(r["solicitado_em"]), r["valor_centavos"],
                     _data(r["pago_em"])) if r else None


def buscar_politica_vigente(con: sqlite3.Connection, tema: str, dia: date) -> dict | None:
    """Política vigente numa data: é aqui que o 'RAG' vira uma consulta SQL simples."""
    p = con.execute(
        "SELECT * FROM politicas WHERE tema = ? AND vigente_de <= ? "
        "AND (vigente_ate IS NULL OR vigente_ate >= ?)", (tema, dia.isoformat(), dia.isoformat())).fetchone()
    return dict(p) if p else None
