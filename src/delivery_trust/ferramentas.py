"""Ferramentas do agente: as ÚNICAS formas de o LLM acessar dados.

Princípios:
- O LLM escolhe QUAL ferramenta chamar; o código executa e devolve o resultado.
- Toda conta e toda decisão (incluindo "é divergência?") acontece aqui, no código.
- O cliente_id vem da SESSÃO (passado ao criar Ferramentas), nunca de argumento do LLM.
- Erros viram respostas {"erro": ...}: o agente lê e decide (ex.: se abster), sem quebrar.
"""
import json
from datetime import date

from delivery_trust import banco
from delivery_trust.regras import (
    conciliar, reais, subtotal_centavos, verificar_beneficio_clube, verificar_cupom,
    verificar_reembolso,
)

ERRO_PEDIDO = "Pedido não encontrado para este cliente."


def _ferramenta(nome: str, descricao: str, propriedades: dict) -> dict:
    """Monta a descrição de uma ferramenta no formato que o LLM entende (JSON Schema)."""
    return {"type": "function", "function": {
        "name": nome, "description": descricao,
        "parameters": {"type": "object", "properties": propriedades,
                       "required": list(propriedades)}}}


PEDIDO_ID = {"pedido_id": {"type": "string", "description": "Código do pedido, ex.: P04"}}

DEFINICOES = [
    _ferramenta("consultar_pedido",
                "Dados do pedido: itens, taxas, desconto, cupom, total cobrado e a linha do tempo do "
                "preço (cardápio, carrinho, checkout, cobrado). Use primeiro.", PEDIDO_ID),
    _ferramenta("conferir_total",
                "Confere se o total cobrado bate com itens + taxas - desconto. Aponta itens cobrados "
                "e não entregues e diferenças sem explicação.", PEDIDO_ID),
    _ferramenta("verificar_clube",
                "Verifica se o cliente tinha direito ao frete grátis do Clube na data do pedido e "
                "se houve divergência (direito ao frete grátis, mas frete cobrado).", PEDIDO_ID),
    _ferramenta("verificar_cupom",
                "Verifica se o cupom do pedido era válido, qual desconto deveria ter sido aplicado e "
                "se houve divergência.", PEDIDO_ID),
    _ferramenta("verificar_reembolso",
                "Situação do reembolso do pedido: pago, dentro do prazo ou atrasado.", PEDIDO_ID),
    _ferramenta("consultar_politica",
                "Texto da política vigente numa data. Use para citar a regra na explicação.",
                {"tema": {"type": "string", "enum": ["clube", "reembolso", "taxas", "cupons"]},
                 "data": {"type": "string", "description": "Data AAAA-MM-DD (normalmente a do pedido)"}}),
]


class Ferramentas:
    def __init__(self, con, cliente_id: str, hoje: date):
        self.con = con
        self.cliente_id = cliente_id  # da sessão: o LLM não consegue trocar
        self.hoje = hoje

    def executar(self, nome: str, argumentos_json: str) -> dict:
        """Executa uma ferramenta pedida pelo LLM. Nunca levanta exceção: devolve {"erro": ...}."""
        metodo = getattr(self, f"_{nome}", None) if nome in {d["function"]["name"] for d in DEFINICOES} else None
        if metodo is None:
            return {"erro": f"Ferramenta desconhecida: {nome}"}
        try:
            argumentos = json.loads(argumentos_json or "{}")
            return metodo(**argumentos)
        except (json.JSONDecodeError, TypeError, ValueError) as e:
            return {"erro": f"Argumentos inválidos para {nome}: {e}"}

    # ---------- uma função por ferramenta ----------

    def _pedido(self, pedido_id: str):
        return banco.buscar_pedido(self.con, str(pedido_id).strip().upper(), self.cliente_id)

    def _consultar_pedido(self, pedido_id: str) -> dict:
        p = self._pedido(pedido_id)
        if p is None:
            return {"erro": ERRO_PEDIDO}
        taxa = lambda v: reais(v) if v is not None else "não informado"  # noqa: E731
        return {
            "pedido": p.id, "restaurante": p.restaurante, "data": p.data.isoformat(), "status": p.status,
            "itens": [{"nome": i.nome, "quantidade": i.quantidade,
                       "preco_unitario": reais(i.preco_unitario_centavos),
                       "total": reais(i.quantidade * i.preco_unitario_centavos),
                       "entregue": i.entregue} for i in p.itens],
            "subtotal": reais(subtotal_centavos(p)),
            "taxa_entrega": taxa(p.taxa_entrega_centavos),
            "taxa_servico": taxa(p.taxa_servico_centavos),
            "desconto": reais(p.desconto_centavos), "cupom": p.cupom,
            "total_cobrado": reais(p.total_cobrado_centavos),
            "linha_do_tempo_preco": [{"etapa": e.etapa, "valor": reais(e.valor_centavos)}
                                     for e in p.eventos_preco],
        }

    def _conferir_total(self, pedido_id: str) -> dict:
        p = self._pedido(pedido_id)
        if p is None:
            return {"erro": ERRO_PEDIDO}
        c = conciliar(p)
        return {"status": c.status, "observacoes": c.observacoes,
                "total_calculado": reais(c.total_calculado_centavos) if c.total_calculado_centavos is not None else None,
                "total_cobrado": reais(c.total_cobrado_centavos),
                "diferenca": reais(c.diferenca_centavos) if c.diferenca_centavos is not None else None}

    def _verificar_clube(self, pedido_id: str) -> dict:
        p = self._pedido(pedido_id)
        if p is None:
            return {"erro": ERRO_PEDIDO}
        r = verificar_beneficio_clube(p, banco.buscar_assinatura(self.con, self.cliente_id),
                                      banco.buscar_politicas_clube(self.con))
        frete = p.taxa_entrega_centavos
        divergencia = r.status == "elegivel" and bool(frete)
        motivos = list(r.motivos)
        if divergencia:
            motivos.append(f"Taxa de entrega de {reais(frete)} cobrada mesmo com direito a frete grátis.")
        return {"status": r.status, "motivos": motivos,
                "taxa_entrega_cobrada": reais(frete) if frete is not None else None,
                "divergencia": divergencia}

    def _verificar_cupom(self, pedido_id: str) -> dict:
        p = self._pedido(pedido_id)
        if p is None:
            return {"erro": ERRO_PEDIDO}
        if not p.cupom:
            return {"status": "sem_cupom", "motivos": ["Nenhum cupom foi usado neste pedido."],
                    "divergencia": False}
        r = verificar_cupom(p, banco.buscar_cupom(self.con, p.cupom))
        esperado = r.desconto_esperado_centavos
        divergencia = r.status == "elegivel" and esperado is not None and p.desconto_centavos < esperado
        motivos = list(r.motivos)
        if divergencia:
            motivos.append(f"Desconto aplicado foi {reais(p.desconto_centavos)}; deveria ser {reais(esperado)}.")
        return {"status": r.status, "cupom": p.cupom, "motivos": motivos,
                "desconto_esperado": reais(esperado) if esperado is not None else None,
                "desconto_aplicado": reais(p.desconto_centavos), "divergencia": divergencia}

    def _verificar_reembolso(self, pedido_id: str) -> dict:
        p = self._pedido(pedido_id)
        if p is None:
            return {"erro": ERRO_PEDIDO}
        reembolso = banco.buscar_reembolso(self.con, p.id)
        if reembolso is None:
            return {"status": "sem_reembolso", "motivos": ["Não há pedido de reembolso para este pedido."],
                    "divergencia": False}
        politica = banco.buscar_politica_vigente(self.con, "reembolso", reembolso.solicitado_em)
        prazo = json.loads(politica["parametros"])["prazo_dias"]
        r = verificar_reembolso(reembolso, prazo, self.hoje)
        return {"status": r.status, "valor": reais(reembolso.valor_centavos),
                "dias_decorridos": r.dias_decorridos, "prazo_dias": r.prazo_dias,
                "motivos": r.motivos, "divergencia": r.status == "atrasado"}

    def _consultar_politica(self, tema: str, data: str) -> dict:
        politica = banco.buscar_politica_vigente(self.con, tema, date.fromisoformat(data))
        if politica is None:
            return {"erro": f"Nenhuma política de '{tema}' vigente em {data}."}
        return {"tema": tema, "versao": politica["versao"], "vigente_de": politica["vigente_de"],
                "vigente_ate": politica["vigente_ate"], "texto": politica["texto"]}
