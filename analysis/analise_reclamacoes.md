# Dia 1: a dor em números

**Fonte:** painel Estatísticas do Consumidor.gov.br (Power BI público), com dados atualizados até dez/2026 e consultado em 01/12/2026.
**Filtro:** empresas iFood e 99Food, todas as UFs. Keeta: pendente.

## Número 1

> Em 2026, **pelo menos 40%** das ~40 mil reclamações contra iFood e 99Food no Consumidor.gov.br
> são sobre **dinheiro**: reembolso que não chega ou cobrança indevida. Se entram também as ofertas
> e promoções não cumpridas, a proporção sobe para **~48%**.

## Por que "entre 40% e 48%"

Lendo os nomes completos das categorias, uma delas não é só sobre dinheiro. Por isso o número tem duas versões:

| Grupo | Categoria (nome completo no painel) | Conta como dinheiro? |
|---|---|---|
| Reembolso | Dificuldade / atraso na devolução de valores pagos / reembolso / retenção de valores | Sim |
| Cobrança | Cobrança por serviço não fornecido / em desacordo com a utilização / fora do prazo | Sim |
| Cobrança | Cobrança após cancelamento do serviço | Sim |
| Cobrança | Cobrança por serviço/produto não contratado | Sim |
| Cobrança | Cobrança de tarifas, taxas, valores... | Sim |
| Oferta | Oferta não cumprida / serviço não fornecido / venda enganosa / publicidade enganosa | Em parte: mistura promoção/cupom com serviço não entregue |

- **Versão conservadora (40%):** reembolso + cobranças.
- **Versão ampla (48%):** acrescenta a categoria de oferta.

## Dados por empresa e ano

| Empresa | Ano | Reclamações | Reembolso + cobrança | + Oferta |
|---|---|---|---|---|
| iFood | 2024 | 10.515 | 43,6% | 52,9% |
| iFood | 2025 | 10.869 | 41,5% | 50,2% |
| iFood | 2026 | 30.836 | ≥37,7% | ≥45,8% |
| 99Food | 2025 | 392 | ≥34,7% | ≥49,2% |
| 99Food | 2026 | 9.357 | ≥47,6% | ≥57,4% |

"≥" indica que alguma categoria de cobrança ficou fora das ~12 que o painel mostra. O número real é igual ou um pouco maior.

## Outros achados

- **Reembolso é o problema mais reclamado isolado:** 23% no iFood e 25% na 99Food em 2026.
- **"Produto entregue incompleto / diferente do pedido"** vem em 2º lugar (17%). Não é cobrança, mas costuma gerar pedido de reembolso.
- As reclamações contra o iFood **quase triplicaram** de 2025 para 2026 (10,9 mil → 30,8 mil). A causa não aparece nos dados.
- 96% dos consumidores procuraram a empresa **antes** de reclamar: a reclamação chega depois de o atendimento falhar.
- A satisfação com o atendimento ficou entre 2,1 e 2,6, numa escala de 1 a 5.

## Limitações (dizer na entrevista)

- Conta só quem reclamou formalmente na plataforma, não todos os clientes.
- A categoria é escolhida pelo consumidor, então pode haver classificação imprecisa.
- O painel mostra só as ~12 categorias principais; as porcentagens foram lidas da tela.
- A busca por "99" pode incluir 99App/99Pay: cerca de 3% das reclamações de 2026 são de mobilidade.

## Impacto no escopo

Os cenários prioritários dos dados sintéticos passam a ser:

1. **Reembolso atrasado** após cancelamento ou item faltante → nova ferramenta `check_refund_status` (prazo da política × dias desde o cancelamento).
2. **Cobrança por item não entregue** ou cobrança após cancelamento.
3. **Cupom/promoção não aplicado.**
4. **Taxas inesperadas** (entrega e serviço).
