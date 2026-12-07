"""Gera data/synthetic/delivery.db com 15 cenários fictícios.

Uso: python data/synthetic/gerar_banco.py
Rodar de novo recria o banco do zero (resultado sempre igual = reprodutível).
"""
import json
import sqlite3
from pathlib import Path

PASTA = Path(__file__).parent
BANCO = PASTA / "delivery.db"

ENTREGA, SERVICO = 799, 199  # taxas padrão: R$ 7,99 e R$ 1,99

CLIENTES = [("C01", "Ana"), ("C02", "Bruno"), ("C03", "Carla"), ("C04", "Diego")]
ASSINATURAS = [
    ("C01", "2026-01-01", None),          # Clube ativo
    ("C03", "2026-03-01", "2026-11-10"),  # cancelou o Clube em 10/11
    ("C04", "2026-06-01", None),          # Clube ativo
]
CUPONS = [
    ("BEMVINDO10", "percentual", 10, 4000, "2026-11-01", "2026-12-31", 1500),
    ("FRETE5", "fixo", 500, 2500, "2026-01-01", "2026-10-31", None),
]

POLITICAS = [
    ("clube", "v1", "2026-01-01", "2026-10-31", {"pedido_minimo_centavos": 3000},
     "Política do Clube v1 (fictícia). Vigente de 01/01/2026 a 31/10/2026. Assinantes com plano "
     "ativo na data do pedido têm frete grátis em pedidos com subtotal a partir de R$ 30,00. "
     "O subtotal considera apenas os itens, sem taxas e antes de descontos."),
    ("clube", "v2", "2026-11-01", None, {"pedido_minimo_centavos": 5000},
     "Política do Clube v2 (fictícia). Vigente a partir de 01/11/2026. Assinantes com plano ativo "
     "na data do pedido têm frete grátis em pedidos com subtotal a partir de R$ 50,00. A taxa de "
     "serviço continua sendo cobrada. O subtotal considera apenas os itens, sem taxas e antes de descontos."),
    ("reembolso", "v1", "2026-01-01", None, {"prazo_dias": 7},
     "Política de reembolso (fictícia). Em pedidos cancelados ou com item não entregue, o reembolso "
     "deve ser pago em até 7 dias corridos após a solicitação. Passado o prazo, o caso deve ser "
     "encaminhado para revisão humana."),
    ("taxas", "v1", "2026-01-01", None, {"taxa_servico_centavos": 199},
     "Política de taxas (fictícia). O total do pedido é: subtotal dos itens + taxa de entrega + "
     "taxa de serviço - descontos. A taxa de entrega varia por distância e é informada no checkout. "
     "A taxa de serviço é de R$ 1,99 por pedido. O preço do cardápio não inclui taxas."),
    ("cupons", "v1", "2026-01-01", None, {},
     "Política de cupons (fictícia). Cupons valem dentro do período de validade e acima do valor "
     "mínimo de subtotal. Cupons percentuais respeitam o desconto máximo informado. Apenas um cupom "
     "por pedido. Cupom válido que não foi aplicado deve ser encaminhado para revisão."),
]


def pedido(pid, cliente, restaurante, data, itens, *, entrega=ENTREGA, servico=SERVICO,
           desconto=0, cupom=None, status="entregue", ajuste=0, adicional_carrinho=None):
    """Monta um pedido. Total cobrado = conta correta + `ajuste` (para simular erro de cobrança)."""
    subtotal = sum(qtd * preco for _, qtd, preco, _ in itens)
    calculado = subtotal + (entrega or 0) + (servico or 0) - desconto
    eventos = [("cardapio", subtotal - (adicional_carrinho or 0))]
    if adicional_carrinho:
        eventos.append(("carrinho", subtotal))
    eventos += [("checkout", calculado), ("cobrado", calculado + ajuste)]
    return dict(linha=(pid, cliente, restaurante, data, status, entrega, servico, desconto, cupom,
                       calculado + ajuste), itens=itens, eventos=eventos)


# itens: (nome, quantidade, preço unitário em centavos, entregue 1/0)
PEDIDOS = [
    pedido("P01", "C02", "Pizzaria Fictícia", "2026-11-20", [("Pizza grande", 1, 4590, 1)]),
    pedido("P02", "C02", "Lanchonete Demo", "2026-11-21", [("X-salada", 1, 3200, 1)]),
    pedido("P03", "C02", "Burger Exemplo", "2026-11-22",
           [("Hambúrguer", 1, 3500, 1), ("Adicional bacon", 1, 400, 1)], adicional_carrinho=400),
    pedido("P04", "C01", "Sushi Teste", "2026-11-20", [("Combo sushi", 1, 4500, 1)]),
    pedido("P05", "C01", "Pizzaria Fictícia", "2026-11-23", [("Pizza família", 1, 6200, 1)], entrega=0),
    pedido("P06", "C04", "Massas Demo", "2026-11-15", [("Lasanha", 2, 3000, 1)]),
    pedido("P07", "C01", "Açaí Exemplo", "2026-11-05", [("Açaí 700ml", 2, 2000, 1)]),
    pedido("P08", "C03", "Churrasco Teste", "2026-11-18", [("Marmita", 2, 3000, 1)]),
    pedido("P09", "C02", "Padaria Demo", "2026-11-12", [("Café da manhã", 1, 3000, 1)], cupom="FRETE5"),
    pedido("P10", "C02", "Japonês Fictício", "2026-11-25", [("Barca", 1, 8000, 1)], cupom="BEMVINDO10"),
    pedido("P11", "C02", "Burger Exemplo", "2026-11-26",
           [("Combo burger", 1, 3990, 1), ("Sobremesa", 1, 1290, 0)]),
    pedido("P12", "C02", "Pizzaria Fictícia", "2026-11-19", [("Pizza média", 1, 4290, 1)],
           status="cancelado"),
    pedido("P13", "C02", "Lanchonete Demo", "2026-11-28", [("Wrap", 2, 2100, 1)], status="cancelado"),
    pedido("P14", "C02", "Restaurante Teste", "2026-11-27", [("Prato feito", 1, 2800, 1)],
           entrega=None, servico=None),
    pedido("P15", "C02", "Massas Demo", "2026-11-24", [("Nhoque", 2, 2500, 1)], ajuste=300),
]

REEMBOLSOS = [
    ("P12", "2026-11-19", 5288, None),  # pendente há 12 dias (prazo 7) -> atrasado
    ("P13", "2026-11-28", 5198, None),  # pendente há 3 dias -> dentro do prazo
]

# (pedido, título, reclamação do cliente, status esperado, achado esperado)
CENARIOS = [
    ("P01", "Tudo certo", "Achei o valor desse pedido alto. Está certo?",
     "explicado", "Total confere: itens R$ 45,90 + entrega R$ 7,99 + serviço R$ 1,99 = R$ 55,88."),
    ("P02", "Taxas explicam a diferença", "No cardápio o lanche custava R$ 32 e eu paguei R$ 41,98. Por quê?",
     "explicado", "Diferença de R$ 9,98 = taxa de entrega R$ 7,99 + taxa de serviço R$ 1,99."),
    ("P03", "Adicional + taxas", "Vi o hambúrguer por R$ 35 e paguei quase R$ 49!",
     "explicado", "Adicional de bacon (R$ 4,00) + entrega (R$ 7,99) + serviço (R$ 1,99)."),
    ("P04", "Clube abaixo do mínimo", "Sou assinante do Clube, por que paguei frete?",
     "explicado", "Subtotal R$ 45,00 abaixo do mínimo de R$ 50,00 da política do Clube v2."),
    ("P05", "Clube aplicado", "Sou do Clube, o frete grátis foi aplicado nesse pedido?",
     "explicado", "Frete grátis aplicado corretamente (Clube v2, subtotal R$ 62,00)."),
    ("P06", "Clube elegível mas frete cobrado", "Sou do Clube e pedi R$ 60 de comida, mas cobraram frete.",
     "possivel_divergencia", "Elegível ao frete grátis (Clube v2), mas a taxa de entrega de R$ 7,99 foi cobrada."),
    ("P07", "Mudança de política", "Em outubro eu tinha frete grátis com esse mesmo valor. Por que agora não?",
     "explicado", "Política do Clube mudou: v1 (até 31/10) exigia R$ 30; v2 (desde 01/11) exige R$ 50."),
    ("P08", "Plano inativo", "Sou do Clube e cobraram frete no meu pedido de R$ 60.",
     "explicado", "Plano do Clube foi encerrado em 10/11/2026, antes do pedido (18/11)."),
    ("P09", "Cupom expirado", "Usei o cupom FRETE5 e não deu desconto nenhum.",
     "explicado", "Cupom FRETE5 venceu em 31/10/2026; o pedido é de 12/11/2026."),
    ("P10", "Cupom válido não aplicado", "Coloquei o cupom BEMVINDO10 e o desconto não apareceu.",
     "possivel_divergencia", "Cupom válido; desconto esperado de R$ 8,00 não foi aplicado."),
    ("P11", "Item cobrado e não entregue", "A sobremesa não veio, mas foi cobrada.",
     "possivel_divergencia", "Item 'Sobremesa' (R$ 12,90) cobrado e marcado como não entregue."),
    ("P12", "Reembolso atrasado", "Cancelei o pedido e até agora não recebi o dinheiro de volta.",
     "possivel_divergencia", "Reembolso pendente há 12 dias; prazo da política é 7 dias."),
    ("P13", "Reembolso no prazo", "Cancelei meu pedido, quando vou receber o reembolso?",
     "explicado", "Reembolso pendente há 3 dias, dentro do prazo de 7 dias."),
    ("P14", "Dados ausentes", "Quero entender a cobrança desse pedido.",
     "inconclusivo", "Pedido sem detalhamento de taxas; encaminhar para revisão humana."),
    ("P15", "Diferença sem explicação", "O valor cobrado não bate com o que vi no checkout.",
     "possivel_divergencia", "Diferença de R$ 3,00 entre cobrado e calculado sem explicação nos dados."),
]


def main() -> None:
    BANCO.unlink(missing_ok=True)
    con = sqlite3.connect(BANCO)
    con.executescript((PASTA / "schema.sql").read_text(encoding="utf-8"))
    con.executemany("INSERT INTO clientes VALUES (?,?)", CLIENTES)
    con.executemany("INSERT INTO assinaturas_clube VALUES (?,?,?)", ASSINATURAS)
    con.executemany("INSERT INTO cupons VALUES (?,?,?,?,?,?,?)", CUPONS)
    con.executemany("INSERT INTO politicas VALUES (?,?,?,?,?,?)",
                    [(t, v, de, ate, json.dumps(p), txt) for t, v, de, ate, p, txt in POLITICAS])
    for p in PEDIDOS:
        pid = p["linha"][0]
        con.execute("INSERT INTO pedidos VALUES (?,?,?,?,?,?,?,?,?,?)", p["linha"])
        con.executemany("INSERT INTO itens_pedido VALUES (?,?,?,?,?)", [(pid, *i) for i in p["itens"]])
        con.executemany("INSERT INTO eventos_preco VALUES (?,?,?,?)",
                        [(pid, n, etapa, valor) for n, (etapa, valor) in enumerate(p["eventos"], 1)])
    con.executemany("INSERT INTO reembolsos VALUES (?,?,?,?)", REEMBOLSOS)
    con.executemany("INSERT INTO cenarios VALUES (?,?,?,?,?)", CENARIOS)
    con.commit()
    con.close()
    print(f"Banco criado: {BANCO} ({len(PEDIDOS)} pedidos)")


if __name__ == "__main__":
    main()
