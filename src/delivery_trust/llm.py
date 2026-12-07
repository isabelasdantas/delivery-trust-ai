"""Cliente do LLM (Gemini pela API compatível com a da OpenAI).

Três cuidados de engenharia aqui:
1. CACHE: a mesma pergunta não é enviada duas vezes. Economiza a cota gratuita e deixa a
   avaliação reprodutível (rodar de novo dá o mesmo resultado).
2. INTERVALO entre chamadas: o plano gratuito limita pedidos por minuto.
3. RETENTATIVA: se a API responder 429 (limite) ou 503 (servidor ocupado), espera e tenta de novo.

Como usar:
    llm = ClienteLLM()
    llm.conversar(mensagens, ferramentas)        # conversa normal / com ferramentas (dia 4)
    llm.estruturado(mensagens, Reclamacao)       # saída estruturada (dia 3)
"""
import hashlib
import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv

from pydantic import BaseModel

from delivery_trust.config import MODELO_PADRAO

load_dotenv()

PASTA_CACHE = Path(__file__).resolve().parents[2] / "data" / "cache"
URL_GEMINI = "https://generativelanguage.googleapis.com/v1beta/openai/"


class RespostaForaDoCache(Exception):
    """No modo demo só usamos respostas já salvas; esta pergunta ainda não foi feita."""


class ClienteLLM:
    def __init__(self, modelo: str | None = None, somente_cache: bool = False):
        self.modelo = modelo or os.getenv("GEMINI_MODEL", MODELO_PADRAO)
        self.somente_cache = somente_cache
        self.intervalo_s = float(os.getenv("LLM_INTERVALO_S", "4"))  # 4s = no máx. 15 chamadas/min
        self._ultima_chamada = 0.0
        self.chamadas_reais = 0
        self._api = None
        if not somente_cache:
            from openai import OpenAI
            self._api = OpenAI(api_key=os.environ["GEMINI_API_KEY"], base_url=URL_GEMINI)

    def conversar(self, mensagens: list[dict], ferramentas: list[dict] | None = None) -> dict:
        """Envia a conversa e devolve {"mensagem": {...}, "tokens_entrada": n, "tokens_saida": n}.

        temperature=0 deixa as respostas o mais previsíveis possível.
        """
        pedido = {"model": self.modelo, "messages": mensagens, "temperature": 0}
        if ferramentas:
            pedido["tools"] = ferramentas
        chave = hashlib.sha256(json.dumps(pedido, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        arquivo = PASTA_CACHE / f"{chave[:32]}.json"

        if arquivo.exists():
            return json.loads(arquivo.read_text(encoding="utf-8"))
        if self.somente_cache:
            raise RespostaForaDoCache()

        resposta = self._chamar_com_retentativa(pedido)
        saida = {
            # model_dump guarda TUDO que a API devolveu, inclusive campos extras que o Gemini
            # exige receber de volta nas chamadas de ferramenta (ex.: "thought signatures").
            "mensagem": resposta.choices[0].message.model_dump(exclude_none=True),
            "tokens_entrada": getattr(resposta.usage, "prompt_tokens", None),
            "tokens_saida": getattr(resposta.usage, "completion_tokens", None),
        }
        PASTA_CACHE.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(json.dumps(saida, ensure_ascii=False, indent=1), encoding="utf-8")
        return saida

    def estruturado(self, mensagens: list[dict], formato: type[BaseModel]) -> BaseModel:
        """Pede uma resposta no formato de uma classe Pydantic (saída estruturada), com cache."""
        pedido = {"model": self.modelo, "messages": mensagens, "temperature": 0,
                  "formato": formato.__name__, "schema": formato.model_json_schema()}
        chave = hashlib.sha256(json.dumps(pedido, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        arquivo = PASTA_CACHE / f"{chave[:32]}.json"

        if arquivo.exists():
            return formato.model_validate_json(arquivo.read_text(encoding="utf-8"))
        if self.somente_cache:
            raise RespostaForaDoCache()

        resposta = self._chamar_com_retentativa(
            {"model": self.modelo, "messages": mensagens, "temperature": 0, "response_format": formato},
            metodo="parse")
        resultado = resposta.choices[0].message.parsed
        PASTA_CACHE.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(resultado.model_dump_json(indent=1), encoding="utf-8")
        return resultado

    def _chamar_com_retentativa(self, pedido: dict, tentativas: int = 4, metodo: str = "create"):
        from openai import InternalServerError, RateLimitError
        for n in range(tentativas):
            espera = self.intervalo_s - (time.time() - self._ultima_chamada)
            if espera > 0:
                time.sleep(espera)
            try:
                self._ultima_chamada = time.time()
                self.chamadas_reais += 1
                return getattr(self._api.chat.completions, metodo)(**pedido)
            except (RateLimitError, InternalServerError):  # 429 (limite) ou 5xx (servidor ocupado)
                if n == tentativas - 1:
                    raise
                time.sleep(15 * (n + 1))  # espera 15s, 30s, 45s e tenta de novo
