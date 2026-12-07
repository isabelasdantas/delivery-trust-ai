"""Regras de negócio determinísticas. Funções puras: recebem dados, devolvem resultado.
Nada de banco, nada de LLM aqui — por isso são fáceis de testar."""
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from delivery_trust.modelos import (
    AssinaturaClube, Conciliacao, Cupom, Pedido, PoliticaClube, Reembolso, ResultadoReembolso,
    ResultadoVerificacao,
)


def reais(centavos: int) -> str:
    """Formata centavos como R$ 1.234,56."""
    sinal = "-" if centavos < 0 else ""
    inteiro, resto = divmod(abs(centavos), 100)
    return f"{sinal}R$ {inteiro:,}".replace(",", ".") + f",{resto:02d}"


def subtotal_centavos(pedido: Pedido) -> int:
    """Soma dos itens cobrados (quantidade x preço unitário)."""
    return sum(item.quantidade * item.preco_unitario_centavos for item in pedido.itens)


# ---------------- EXEMPLO PRONTO (leia antes de fazer as outras) ----------------

def verificar_cupom(pedido: Pedido, cupom: Cupom | None) -> ResultadoVerificacao:
    if cupom is None:
        return ResultadoVerificacao("inconclusivo", ["Cupom não encontrado na base."])

    if not (cupom.valido_de <= pedido.data <= cupom.valido_ate):
        return ResultadoVerificacao(
            "nao_elegivel",
            [f"Cupom {cupom.codigo} válido de {cupom.valido_de:%d/%m/%Y} a "
             f"{cupom.valido_ate:%d/%m/%Y}; o pedido é de {pedido.data:%d/%m/%Y}."],
        )

    subtotal = subtotal_centavos(pedido)
    if subtotal < cupom.pedido_minimo_centavos:
        return ResultadoVerificacao(
            "nao_elegivel",
            [f"Subtotal {reais(subtotal)} abaixo do mínimo do cupom "
             f"({reais(cupom.pedido_minimo_centavos)})."],
        )

    if cupom.tipo == "fixo":
        desconto = cupom.valor
    else:  # percentual: Decimal + arredondamento explícito (meio centavo arredonda para cima)
        desconto = int((Decimal(subtotal) * cupom.valor / 100).quantize(Decimal("1"), ROUND_HALF_UP))
    if cupom.desconto_maximo_centavos is not None:
        desconto = min(desconto, cupom.desconto_maximo_centavos)

    return ResultadoVerificacao(
        "elegivel",
        [f"Cupom {cupom.codigo} válido; desconto esperado de {reais(desconto)}."],
        desconto_esperado_centavos=desconto,
    )


# ---------------- SUA VEZ ----------------
# Rode `python -m pytest -v` e faça os testes passarem um por um. Use verificar_cupom como modelo.


def conciliar(pedido: Pedido) -> Conciliacao:
    """Confere se o total cobrado bate com a soma dos componentes.

    total calculado = subtotal dos itens + taxa de entrega + taxa de serviço - desconto
    diferença       = total cobrado - total calculado

    Regras de status:
    - Se faltar a taxa de entrega OU a de serviço (None) -> "inconclusivo"
      (sem cálculo: itens, total calculado e diferença ficam None).
    - Se algum item tem entregue=False -> anotar em observacoes (com o nome do item) e
      "possivel_divergencia", mesmo que a conta bata.
    - Se a diferença for diferente de zero -> anotar em observacoes e "possivel_divergencia".
    - Caso contrário -> "explicado".
    """
    cobrado = pedido.total_cobrado_centavos

    # 1. Sem as duas taxas não dá para fazer a conta: melhor admitir do que chutar.
    if pedido.taxa_entrega_centavos is None or pedido.taxa_servico_centavos is None:
        return Conciliacao(None, None, cobrado, None, "inconclusivo",
                           ["Pedido sem detalhamento das taxas; não é possível conferir o total."])

    # 2. A conta: itens + entrega + serviço - desconto.
    itens = subtotal_centavos(pedido)
    calculado = itens + pedido.taxa_entrega_centavos + pedido.taxa_servico_centavos - pedido.desconto_centavos
    diferenca = cobrado - calculado

    # 3. Juntar todos os problemas encontrados (pode haver mais de um).
    observacoes = []
    for item in pedido.itens:
        if not item.entregue:
            valor = item.quantidade * item.preco_unitario_centavos
            observacoes.append(f"Item '{item.nome}' ({reais(valor)}) cobrado e marcado como não entregue.")
    if diferenca != 0:
        observacoes.append(f"Diferença de {reais(diferenca)} entre o cobrado ({reais(cobrado)}) "
                           f"e o calculado ({reais(calculado)}).")

    status = "possivel_divergencia" if observacoes else "explicado"
    if status == "explicado":
        observacoes.append(
            f"Total confere: itens {reais(itens)} + entrega {reais(pedido.taxa_entrega_centavos)} + "
            f"serviço {reais(pedido.taxa_servico_centavos)} - desconto {reais(pedido.desconto_centavos)} "
            f"= {reais(calculado)}.")

    return Conciliacao(itens, calculado, cobrado, diferenca, status, observacoes)


def verificar_beneficio_clube(pedido: Pedido, assinatura: AssinaturaClube | None,
                              politicas: list[PoliticaClube]) -> ResultadoVerificacao:
    """O cliente tinha direito ao frete grátis do Clube neste pedido?

    Ordem das verificações:
    1. Achar a política VIGENTE na data do pedido
       (vigente_de <= data <= vigente_ate; vigente_ate None = sem data de fim).
       Nenhuma -> "inconclusivo".
    2. Assinatura ativa na data do pedido? (None, ou data fora de inicio..fim) -> "nao_elegivel".
    3. Subtotal abaixo do mínimo da política -> "nao_elegivel".
    4. Senão -> "elegivel".
    Sempre cite a versão da política (ex.: "v2") no texto de motivos.
    """
    data = pedido.data

    # 1. Qual regra valia no dia do pedido? (vigente_ate None = ainda vale)
    politica = next((p for p in politicas
                     if p.vigente_de <= data and (p.vigente_ate is None or data <= p.vigente_ate)), None)
    if politica is None:
        return ResultadoVerificacao("inconclusivo",
                                    [f"Nenhuma política do Clube vigente em {data:%d/%m/%Y}."])

    # 2. O plano estava ativo no dia do pedido? (fim None = ainda ativo)
    ativa = (assinatura is not None and assinatura.inicio <= data
             and (assinatura.fim is None or data <= assinatura.fim))
    if not ativa:
        return ResultadoVerificacao(
            "nao_elegivel",
            [f"Sem assinatura do Clube ativa em {data:%d/%m/%Y} (política {politica.versao})."])

    # 3. O subtotal atinge o mínimo da política daquela data?
    subtotal = subtotal_centavos(pedido)
    if subtotal < politica.pedido_minimo_centavos:
        return ResultadoVerificacao(
            "nao_elegivel",
            [f"Subtotal {reais(subtotal)} abaixo do mínimo de {reais(politica.pedido_minimo_centavos)} "
             f"da política do Clube {politica.versao}."])

    return ResultadoVerificacao(
        "elegivel",
        [f"Frete grátis pela política do Clube {politica.versao}: subtotal {reais(subtotal)} "
         f"atinge o mínimo de {reais(politica.pedido_minimo_centavos)}."])


def verificar_reembolso(reembolso: Reembolso, prazo_dias: int, hoje: date) -> ResultadoReembolso:
    """O reembolso está atrasado?

    - Já pago (pago_em não é None) -> "pago"; dias_decorridos = dias entre a solicitação e o pagamento.
    - Pendente: dias_decorridos = dias entre a solicitação e `hoje`.
        <= prazo_dias -> "dentro_do_prazo"   (o último dia ainda conta como no prazo)
        >  prazo_dias -> "atrasado"
    Dica: subtrair duas datas dá um timedelta; use .days para pegar o número de dias.
    """
    if reembolso.pago_em is not None:
        dias = (reembolso.pago_em - reembolso.solicitado_em).days
        return ResultadoReembolso("pago", dias, prazo_dias,
                                  [f"Reembolso de {reais(reembolso.valor_centavos)} pago em "
                                   f"{reembolso.pago_em:%d/%m/%Y}, {dias} dia(s) após a solicitação."])

    dias = (hoje - reembolso.solicitado_em).days
    if dias <= prazo_dias:  # o último dia ainda está no prazo
        return ResultadoReembolso("dentro_do_prazo", dias, prazo_dias,
                                  [f"Reembolso pendente há {dias} dia(s), dentro do prazo de {prazo_dias} dias."])
    return ResultadoReembolso("atrasado", dias, prazo_dias,
                              [f"Reembolso pendente há {dias} dia(s); o prazo da política é de "
                               f"{prazo_dias} dias. Encaminhar para revisão humana."])
