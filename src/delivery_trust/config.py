"""Configurações do projeto num lugar só."""
from datetime import date

# "Hoje" fixo: os cenários foram montados para esta data. Assim os resultados
# (ex.: reembolso atrasado há 12 dias) são sempre os mesmos, em qualquer dia que você rodar.
DATA_REFERENCIA = date(2026, 12, 1)

MODELO_PADRAO = "gemini-3.5-flash-lite"  # troque no .env com GEMINI_MODEL=...
MAX_PASSOS_AGENTE = 6               # limite de idas e vindas com o LLM por análise
