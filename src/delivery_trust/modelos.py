"""Modelos do domínio.

Dinheiro é sempre guardado em CENTAVOS (int). Nunca usamos float para dinheiro:
0.1 + 0.2 em float dá 0.30000000000000004. Com inteiros, a conta é exata.
"""
from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class Item:
    nome: str
    quantidade: int
    preco_unitario_centavos: int
    entregue: bool = True  # False = item cobrado, mas que não chegou


@dataclass(frozen=True)
class EventoPreco:
    """Um ponto da linha do tempo do preço: cardápio, carrinho, checkout ou cobrado."""
    etapa: str
    valor_centavos: int


@dataclass(frozen=True)
class Pedido:
    id: str
    cliente_id: str
    restaurante: str
    data: date
    status: str  # "entregue" | "cancelado"
    itens: list[Item]
    taxa_entrega_centavos: int | None  # None = dado ausente
    taxa_servico_centavos: int | None  # None = dado ausente
    desconto_centavos: int
    cupom: str | None
    total_cobrado_centavos: int
    eventos_preco: list[EventoPreco] = field(default_factory=list)


@dataclass(frozen=True)
class AssinaturaClube:
    """Assinatura do Clube. fim=None significa que ainda está ativa."""
    cliente_id: str
    inicio: date
    fim: date | None


@dataclass(frozen=True)
class PoliticaClube:
    """Regra do Clube: frete grátis a partir de um subtotal mínimo."""
    versao: str
    vigente_de: date
    vigente_ate: date | None  # None = vigente sem data de fim
    pedido_minimo_centavos: int


@dataclass(frozen=True)
class Cupom:
    codigo: str
    tipo: str  # "fixo" (valor em centavos) | "percentual" (valor em %)
    valor: int
    pedido_minimo_centavos: int
    valido_de: date
    valido_ate: date
    desconto_maximo_centavos: int | None = None


@dataclass(frozen=True)
class Reembolso:
    pedido_id: str
    solicitado_em: date
    valor_centavos: int
    pago_em: date | None  # None = ainda não pago


# ---------- Resultados das regras ----------

@dataclass(frozen=True)
class Conciliacao:
    itens_centavos: int | None
    total_calculado_centavos: int | None
    total_cobrado_centavos: int
    diferenca_centavos: int | None  # cobrado - calculado
    status: str  # "explicado" | "possivel_divergencia" | "inconclusivo"
    observacoes: list[str]


@dataclass(frozen=True)
class ResultadoVerificacao:
    status: str  # "elegivel" | "nao_elegivel" | "inconclusivo"
    motivos: list[str]
    desconto_esperado_centavos: int | None = None


@dataclass(frozen=True)
class ResultadoReembolso:
    status: str  # "pago" | "dentro_do_prazo" | "atrasado"
    dias_decorridos: int
    prazo_dias: int
    motivos: list[str]
