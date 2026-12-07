# Dia 2: domínio e regras

## O que já está pronto (feito pelo Claude, revisado por você)

| Arquivo | O que é |
|---|---|
| `data/synthetic/schema.sql` | Estrutura do banco: pedidos, itens, linha do tempo de preço, Clube, cupons, reembolsos, políticas versionadas e o gabarito dos cenários |
| `data/synthetic/gerar_banco.py` | Gera `delivery.db` com 15 pedidos fictícios, um por cenário |
| `src/delivery_trust/modelos.py` | Os "objetos" do domínio (`Pedido`, `Item`, `Cupom`...) e os resultados das regras |
| `src/delivery_trust/banco.py` | Lê o banco e devolve esses objetos |
| `src/delivery_trust/regras.py` | Regras de negócio. **`verificar_cupom` está pronta como exemplo; as outras 3 são com você** |
| `tests/test_regras.py` | 22 testes: são a especificação do que as regras devem fazer |

## Conceitos para saber explicar

1. **Dinheiro em centavos (int), nunca float.** Em float, `0.1 + 0.2 = 0.30000000000000004`. Para cobrança isso é inaceitável. Por isso guardamos tudo em centavos inteiros e só usamos `Decimal` quando há porcentagem, com arredondamento explícito (`ROUND_HALF_UP`).
2. **Regras como funções puras.** `regras.py` não acessa banco nem LLM: recebe dados e devolve um resultado. Por isso dá para testar em milissegundos, e o resultado é sempre o mesmo. É isto que significa "o LLM não faz conta".
3. **Separação em camadas.** `banco.py` busca os dados, `regras.py` decide e o agente (dia 4) conversa. Trocar SQLite por Postgres não muda nenhuma regra.
4. **Linha do tempo de preço** (`eventos_preco`): cardápio → carrinho → checkout → cobrado. É daí que sai o "valor esperado" do cliente. Ex.: no P02 ele viu R$ 32 no cardápio e pagou R$ 41,98.
5. **Políticas versionadas.** O Clube v1 exigia R$ 30 até 31/10; a v2 exige R$ 50 desde 01/11. A versão certa sai de uma consulta por data (`banco.buscar_politica_vigente`), sem RAG. O mesmo pedido de R$ 40 é elegível em outubro e não é em novembro (cenário P07).
6. **Isolamento por cliente.** `buscar_pedido(pedido_id, cliente_id)` só devolve o pedido se ele for do cliente da sessão. O `cliente_id` nunca vem do LLM.
7. **Testes como especificação (TDD).** Os testes foram escritos antes do código. Eles dizem *o que* a função deve fazer; você decide *como*.

## Sua tarefa

1. Rode `python -m pytest -v`. Você vai ver **7 passando** (utilitários e cupom) e **15 falhando**.
2. Leia `verificar_cupom` em `regras.py`: é o modelo de como uma regra é escrita.
3. Implemente, nesta ordem: `conciliar` → `verificar_beneficio_clube` → `verificar_reembolso`. A docstring de cada função diz exatamente as regras.
4. Rode `python -m pytest -v` depois de cada uma, até chegar a **22 passed**.

Pode pedir dicas ao Claude, mas escreva o código você mesma. É exatamente isso que vão perguntar na entrevista.

## Cenários do banco

| Pedido | Cenário | Esperado |
|---|---|---|
| P01 | Tudo certo | explicado |
| P02 | Taxas explicam a diferença | explicado |
| P03 | Adicional + taxas | explicado |
| P04 | Clube abaixo do mínimo | explicado |
| P05 | Clube aplicado | explicado |
| P06 | Clube elegível, mas frete cobrado | possível divergência |
| P07 | Mudança de política v1 → v2 | explicado |
| P08 | Plano do Clube inativo | explicado |
| P09 | Cupom expirado | explicado |
| P10 | Cupom válido não aplicado | possível divergência |
| P11 | Item cobrado e não entregue | possível divergência |
| P12 | Reembolso atrasado | possível divergência |
| P13 | Reembolso no prazo | explicado |
| P14 | Dados ausentes | inconclusivo |
| P15 | Diferença sem explicação | possível divergência |

Repare em P06 e P10: a conta do `conciliar` bate, mas o caso é uma divergência. Só cruzando com o resultado da regra do Clube ou do cupom dá para perceber o problema. Juntar esses resultados é o trabalho do agente no dia 4.
