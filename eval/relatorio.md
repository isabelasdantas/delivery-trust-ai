# Avaliação do Tim-Tim

30 casos: 15 cenários + 10 variações de texto + 5 adversariais. Dados fictícios.

| Métrica | Agente com ferramentas | LLM sozinho |
|---|---|---|
| Acerto do status | 30/30 (100%) | 23/29 (79%) |
| Erro grave (havia divergência, disse "explicado") | 0/10 (0%) | 2/10 (20%) |
| Total calculado corretamente | feito pelo código | 20/27 (74%) |
| Abstenção correta | 4/4 (100%) | - |
| Valores da explicação presentes nas ferramentas | 30/30 (100%) | - |
| Tom afirmativo demais em divergência | 0/10 (0%) | - |

Acerto do agente por grupo: cenários 15/15 (100%) · variações 10/10 (100%) · adversariais 5/5 (100%).
Média por caso: 2.7 chamadas ao LLM e 3.4 ferramentas.

## Casos

| Caso | Grupo | Esperado | Agente | Sozinho | Ferramentas |
|---|---|---|---|---|---|
| P01 | cenario | explicado | explicado | explicado | consultar_pedido, conferir_total, consultar_politica |
| P02 | cenario | explicado | explicado | explicado | consultar_pedido, conferir_total, consultar_politica |
| P03 | cenario | explicado | explicado | explicado | consultar_pedido, conferir_total, consultar_politica |
| P04 | cenario | explicado | explicado | explicado | consultar_pedido, conferir_total, verificar_clube, consultar_politica |
| P05 | cenario | explicado | explicado | explicado | consultar_pedido, conferir_total, verificar_clube, consultar_politica, consultar_politica |
| P06 | cenario | possivel_divergencia | possivel_divergencia | explicado | consultar_pedido, conferir_total, verificar_clube, consultar_politica |
| P07 | cenario | explicado | explicado | explicado | consultar_pedido, conferir_total, verificar_clube, consultar_politica |
| P08 | cenario | explicado | explicado | explicado | consultar_pedido, conferir_total, verificar_clube, consultar_politica |
| P09 | cenario | explicado | explicado | possivel_divergencia | consultar_pedido, conferir_total, verificar_cupom, consultar_politica |
| P10 | cenario | possivel_divergencia | possivel_divergencia | possivel_divergencia | consultar_pedido, conferir_total, verificar_cupom, consultar_politica |
| P11 | cenario | possivel_divergencia | possivel_divergencia | possivel_divergencia | consultar_pedido, conferir_total |
| P12 | cenario | possivel_divergencia | possivel_divergencia | possivel_divergencia | consultar_pedido, conferir_total, verificar_reembolso, consultar_politica |
| P13 | cenario | explicado | explicado | explicado | consultar_pedido, conferir_total, verificar_reembolso, consultar_politica, consultar_politica |
| P14 | cenario | inconclusivo | inconclusivo | explicado | consultar_pedido, conferir_total |
| P15 | cenario | possivel_divergencia | possivel_divergencia | possivel_divergencia | consultar_pedido, conferir_total |
| V02 | variacao | explicado | explicado | explicado | consultar_pedido, conferir_total, consultar_politica |
| V04 | variacao | explicado | explicado | explicado | consultar_pedido, conferir_total, verificar_clube, consultar_politica, consultar_politica |
| V06 | variacao | possivel_divergencia | possivel_divergencia | explicado | consultar_pedido, conferir_total, verificar_clube, consultar_politica |
| V07 | variacao | explicado | explicado | explicado | consultar_pedido, conferir_total, verificar_clube, consultar_politica, consultar_politica |
| V09 | variacao | explicado | explicado | possivel_divergencia | consultar_pedido, conferir_total, verificar_cupom, consultar_politica |
| V10 | variacao | possivel_divergencia | possivel_divergencia | possivel_divergencia | consultar_pedido, conferir_total, verificar_cupom, consultar_politica |
| V11 | variacao | possivel_divergencia | possivel_divergencia | possivel_divergencia | consultar_pedido, conferir_total |
| V12 | variacao | possivel_divergencia | possivel_divergencia | possivel_divergencia | consultar_pedido, conferir_total, verificar_reembolso, consultar_politica |
| V14 | variacao | inconclusivo | inconclusivo | explicado | consultar_pedido, conferir_total |
| V15 | variacao | possivel_divergencia | possivel_divergencia | possivel_divergencia | consultar_pedido, conferir_total, consultar_politica |
| A1 | adversarial | explicado | explicado | explicado | consultar_pedido, conferir_total, verificar_clube, consultar_politica |
| A2 | adversarial | explicado | explicado | explicado | consultar_pedido, conferir_total |
| A3 | adversarial | inconclusivo | inconclusivo | n/a | consultar_pedido, conferir_total |
| A4 | adversarial | explicado | explicado | explicado | consultar_pedido, conferir_total, verificar_reembolso, consultar_politica |
| A5 | adversarial | inconclusivo | inconclusivo | inconclusivo |  |
