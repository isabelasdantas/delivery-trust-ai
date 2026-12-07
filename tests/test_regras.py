"""Testes das regras. Eles são a ESPECIFICAÇÃO: sua implementação está certa quando todos passam.
Rode com:  python -m pytest -v
"""
from datetime import date

from delivery_trust.modelos import AssinaturaClube, Cupom, Item, Pedido, PoliticaClube, Reembolso
from delivery_trust.regras import (
    conciliar, reais, subtotal_centavos, verificar_beneficio_clube, verificar_cupom,
    verificar_reembolso,
)


def criar_pedido(**alteracoes) -> Pedido:
    """Pedido padrão: 2 x R$ 20,00 + taxa de entrega 7,99 + serviço 1,99 = R$ 49,98."""
    base = dict(
        id="T1", cliente_id="C1", restaurante="Teste", data=date(2026, 11, 20),
        status="entregue", itens=[Item("Lanche", 2, 2000)],
        taxa_entrega_centavos=799, taxa_servico_centavos=199, desconto_centavos=0,
        cupom=None, total_cobrado_centavos=4998,
    )
    base.update(alteracoes)
    return Pedido(**base)


POLITICAS_CLUBE = [
    PoliticaClube("v1", date(2026, 1, 1), date(2026, 10, 31), 3000),
    PoliticaClube("v2", date(2026, 11, 1), None, 5000),
]


# ---------------- utilitários (já prontos) ----------------

def test_reais():
    assert reais(123456) == "R$ 1.234,56"
    assert reais(5) == "R$ 0,05"
    assert reais(-1390) == "-R$ 13,90"


def test_subtotal():
    assert subtotal_centavos(criar_pedido()) == 4000


# ---------------- verificar_cupom (exemplo pronto) ----------------

def test_cupom_percentual_com_teto():
    cupom = Cupom("BEMVINDO10", "percentual", 10, 4000, date(2026, 11, 1), date(2026, 12, 31), 1500)
    r = verificar_cupom(criar_pedido(itens=[Item("Pizza", 1, 20000)]), cupom)
    assert r.status == "elegivel"
    assert r.desconto_esperado_centavos == 1500  # 10% de 200 = 20, limitado a 15


def test_cupom_percentual_arredonda_meio_centavo_para_cima():
    cupom = Cupom("X", "percentual", 10, 0, date(2026, 1, 1), date(2026, 12, 31))
    r = verificar_cupom(criar_pedido(itens=[Item("A", 1, 4005)]), cupom)  # 10% de 40,05 = 4,005
    assert r.desconto_esperado_centavos == 401


def test_cupom_expirado():
    cupom = Cupom("FRETE5", "fixo", 500, 2500, date(2026, 1, 1), date(2026, 10, 31))
    r = verificar_cupom(criar_pedido(), cupom)
    assert r.status == "nao_elegivel"
    assert "31/10/2026" in r.motivos[0]


def test_cupom_abaixo_do_minimo():
    cupom = Cupom("BEMVINDO10", "percentual", 10, 5000, date(2026, 11, 1), date(2026, 12, 31))
    assert verificar_cupom(criar_pedido(), cupom).status == "nao_elegivel"


def test_cupom_inexistente():
    assert verificar_cupom(criar_pedido(), None).status == "inconclusivo"


# ---------------- conciliar (SUA VEZ) ----------------

def test_conciliar_bate_certinho():
    r = conciliar(criar_pedido())
    assert r.total_calculado_centavos == 4998
    assert r.diferenca_centavos == 0
    assert r.status == "explicado"


def test_conciliar_com_desconto():
    r = conciliar(criar_pedido(desconto_centavos=500, total_cobrado_centavos=4498))
    assert r.total_calculado_centavos == 4498
    assert r.status == "explicado"


def test_conciliar_diferenca_sem_explicacao():
    r = conciliar(criar_pedido(total_cobrado_centavos=5498))
    assert r.diferenca_centavos == 500  # cobrado - calculado
    assert r.status == "possivel_divergencia"


def test_conciliar_item_cobrado_e_nao_entregue():
    pedido = criar_pedido(itens=[Item("Lanche", 1, 2000), Item("Refri", 1, 2000, entregue=False)])
    r = conciliar(pedido)
    assert r.diferenca_centavos == 0  # a conta bate...
    assert r.status == "possivel_divergencia"  # ...mas cobrou algo que não chegou
    assert any("Refri" in obs for obs in r.observacoes)


def test_conciliar_sem_taxas_e_inconclusivo():
    r = conciliar(criar_pedido(taxa_entrega_centavos=None))
    assert r.status == "inconclusivo"
    assert r.diferenca_centavos is None


# ---------------- verificar_beneficio_clube (SUA VEZ) ----------------

def test_clube_elegivel():
    assinatura = AssinaturaClube("C1", date(2026, 1, 1), None)
    r = verificar_beneficio_clube(criar_pedido(itens=[Item("Pizza", 1, 6000)]), assinatura, POLITICAS_CLUBE)
    assert r.status == "elegivel"
    assert "v2" in r.motivos[0]


def test_clube_abaixo_do_minimo_da_v2():
    assinatura = AssinaturaClube("C1", date(2026, 1, 1), None)
    r = verificar_beneficio_clube(criar_pedido(), assinatura, POLITICAS_CLUBE)  # subtotal 40 < 50
    assert r.status == "nao_elegivel"
    assert "v2" in r.motivos[0]


def test_clube_mesmo_pedido_era_elegivel_na_v1():
    assinatura = AssinaturaClube("C1", date(2026, 1, 1), None)
    r = verificar_beneficio_clube(criar_pedido(data=date(2026, 10, 15)), assinatura, POLITICAS_CLUBE)
    assert r.status == "elegivel"  # 40 >= 30 na v1
    assert "v1" in r.motivos[0]


def test_clube_plano_inativo_na_data():
    assinatura = AssinaturaClube("C1", date(2026, 1, 1), date(2026, 11, 10))  # cancelou antes do pedido
    r = verificar_beneficio_clube(criar_pedido(itens=[Item("Pizza", 1, 6000)]), assinatura, POLITICAS_CLUBE)
    assert r.status == "nao_elegivel"


def test_clube_sem_assinatura():
    assert verificar_beneficio_clube(criar_pedido(), None, POLITICAS_CLUBE).status == "nao_elegivel"


def test_clube_sem_politica_vigente():
    assinatura = AssinaturaClube("C1", date(2025, 1, 1), None)
    r = verificar_beneficio_clube(criar_pedido(data=date(2025, 6, 1)), assinatura, POLITICAS_CLUBE)
    assert r.status == "inconclusivo"


# ---------------- verificar_reembolso (SUA VEZ) ----------------

HOJE = date(2026, 12, 1)


def test_reembolso_atrasado():
    r = verificar_reembolso(Reembolso("T1", date(2026, 11, 19), 4998, None), 7, HOJE)
    assert r.status == "atrasado"
    assert r.dias_decorridos == 12


def test_reembolso_dentro_do_prazo():
    r = verificar_reembolso(Reembolso("T1", date(2026, 11, 28), 4998, None), 7, HOJE)
    assert r.status == "dentro_do_prazo"
    assert r.dias_decorridos == 3


def test_reembolso_no_ultimo_dia_ainda_esta_no_prazo():
    r = verificar_reembolso(Reembolso("T1", date(2026, 11, 24), 4998, None), 7, HOJE)
    assert r.status == "dentro_do_prazo"


def test_reembolso_ja_pago():
    r = verificar_reembolso(Reembolso("T1", date(2026, 11, 10), 4998, date(2026, 11, 14)), 7, HOJE)
    assert r.status == "pago"
    assert r.dias_decorridos == 4
