"""Roda o agente Tim-Tim de verdade (com o Gemini) em um pedido e mostra a trilha.

Uso:  python scripts/rodar_agente.py P06
      python scripts/rodar_agente.py P06 "Sou do Clube e cobraram frete"
Sem texto, usa a reclamação do cenário salvo no banco.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from delivery_trust import banco  # noqa: E402
from delivery_trust.agente import analisar  # noqa: E402
from delivery_trust.llm import ClienteLLM  # noqa: E402

pedido_id = sys.argv[1].upper() if len(sys.argv) > 1 else "P06"
con = banco.conectar()
cenario = con.execute("SELECT c.*, p.cliente_id FROM cenarios c JOIN pedidos p ON p.id = c.pedido_id "
                      "WHERE c.pedido_id = ?", (pedido_id,)).fetchone()
reclamacao = sys.argv[2] if len(sys.argv) > 2 else cenario["reclamacao"]

r = analisar(reclamacao, pedido_id, cenario["cliente_id"], ClienteLLM(), con)

print(f"Reclamação: {reclamacao}\n")
for i, p in enumerate(r.passos, 1):
    print(f"{i}. {p['ferramenta']}({p['argumentos']})")
    print("   ->", json.dumps(p["resultado"], ensure_ascii=False)[:160])
print(f"\nStatus: {r.status}   (esperado: {cenario['status_esperado']})")
print(f"Explicação: {r.explicacao}")
print(f"Chamadas ao LLM: {r.chamadas_llm}" + (f"   ERRO: {r.erro}" if r.erro else ""))
