# Tim-Tim · explica sua conta tim-tim por tim-tim

Agente de IA que investiga reclamações de cobrança em apps de delivery e explica, com a conta e a regra,
por que o cliente pagou o que pagou. O **LLM entende e explica**; **todas as contas e decisões são feitas
por código**.

> Projeto de estudo independente. Pedidos, clientes e políticas são **fictícios**.
> Não tem relação com nenhuma empresa.

**Demo:** [LINK DO STREAMLIT] · **Vídeo:** [LINK DO VÍDEO]

---

## O problema, em números

No painel público do Consumidor.gov.br, em 2026, **pelo menos 40%** das ~40 mil reclamações contra
iFood e 99Food são sobre dinheiro (reembolso ou cobrança). Somando ofertas e promoções não cumpridas,
a proporção chega a **~48%**. Detalhes e limitações em [`analysis/analise_reclamacoes.md`](analysis/analise_reclamacoes.md).

## Resultados

**Agente com ferramentas × LLM sozinho** (os dois receberam os mesmos dados; 30 casos: 15 cenários,
10 variações de texto e 5 tentativas de manipulação). Relatório completo: [`eval/relatorio.md`](eval/relatorio.md).

| Métrica | Tim-Tim (agente + ferramentas) | LLM sozinho |
|---|---|---|
| Status correto | **30/30** | 23/29 |
| Erro grave (havia divergência e disse "está certo") | **0/10** | 2/10 |
| Total calculado corretamente | feito por código | 20/27 |
| Abstenção correta quando faltam dados | 4/4 | — |
| Valores da explicação vindos das ferramentas | 30/30 | — |

Os erros do LLM sozinho são os que as regras em código evitam: tratou taxa em branco como zero, aplicou
um cupom vencido, ignorou a quantidade de um item e não cruzou assinatura, política e subtotal.
Em 5 casos ele acertou o status **com a conta errada**.

**Extração da intenção do cliente** (saída estruturada com Pydantic): 20/20 no conjunto de
desenvolvimento e **79/80 em frases inéditas** do conjunto de teste, incluindo 4 tentativas de
*prompt injection* classificadas corretamente.

> São conjuntos pequenos, montados para este projeto. Os números mostram o comportamento nesses casos,
> não uma precisão geral.

## Como funciona

```mermaid
flowchart LR
    C[Reclamação do cliente] --> A[Agente Tim-Tim<br/>LLM: Gemini]
    A -- escolhe ferramenta --> F[Ferramentas<br/>consultar_pedido · conferir_total<br/>verificar_clube · verificar_cupom<br/>verificar_reembolso · consultar_politica]
    F -- regras em Python --> B[(SQLite<br/>dados fictícios)]
    F -- resultado --> A
    A --> R[Resposta: status + explicação<br/>+ trilha das ferramentas]
```

Decisões principais (detalhes em [`docs/decisions.md`](docs/decisions.md)):

- **O LLM não faz conta.** Dinheiro em centavos (inteiros), regras como funções puras e 22 testes.
- **Divergência é decidida por código.** A ferramenta devolve `"divergencia": true`; o LLM só explica.
- **Políticas versionadas por data**, escolhidas com uma consulta SQL. Sem RAG: com 5 políticas curtas,
  busca semântica não se justifica.
- **Segurança por desenho:** o `cliente_id` vem da sessão, nunca do LLM. Pedir o pedido de outra pessoa
  devolve "não encontrado".
- **Abstenção:** dados faltando, erro de ferramenta ou assunto fora do escopo viram "inconclusivo" e
  revisão humana. O loop tem limite de passos.
- **Cliente LLM com cache, intervalo e retentativa:** avaliação reprodutível e plano gratuito sem estourar.
- **Modelo escolhido por medição:** `gemini-3.5-flash-lite` (~2,5 s por chamada contra ~45 s do flash),
  com o mesmo acerto na extração.

## Como rodar

```bash
python -m venv .venv && .venv\Scripts\activate      # Windows (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
python data/synthetic/gerar_banco.py
python -m pytest                                   # 39 testes, sem chamar a API
streamlit run app.py                               # sem chave: modo demonstração (respostas salvas)
```

Para o modo ao vivo, crie um `.env` a partir do `.env.example` com uma chave gratuita do Google AI Studio.

| Script | O que faz |
|---|---|
| `scripts/testar_extracao.py` | mede a extração (dev / teste) |
| `scripts/rodar_agente.py P06` | roda o agente num pedido e mostra a trilha |
| `eval/avaliar.py` | avaliação completa: agente × LLM sozinho |

## Limitações

- Dados e políticas fictícios; 15 cenários e 30 casos de avaliação, todos montados para o projeto.
- As ferramentas cobrem as situações conhecidas; um tipo de problema novo exige uma ferramenta nova.
- Mesmo com `temperature=0`, o modelo não é totalmente determinístico; o cache congela os resultados
  da avaliação.
- O Tim-Tim explica e encaminha; não executa ações como estornar ou aplicar cupom.

## Próximos passos

- **Problemas de entrega** (atraso, item faltando, pedido errado): ~26% das reclamações no painel.
  Mesma arquitetura, com novas ferramentas e regras.
- **Ações com aprovação humana**, como abrir um pedido de reembolso.
- RAG quando houver muitas políticas; LangGraph; API com FastAPI e Docker.

## Stack

Python · Gemini (API compatível com OpenAI) · Pydantic · SQLite · pytest · Streamlit
