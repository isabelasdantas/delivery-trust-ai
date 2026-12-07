-- Dinheiro sempre em centavos (INTEGER). Datas em texto ISO (AAAA-MM-DD).

CREATE TABLE clientes (
    id   TEXT PRIMARY KEY,
    nome TEXT NOT NULL
);

CREATE TABLE assinaturas_clube (
    cliente_id TEXT NOT NULL REFERENCES clientes(id),
    inicio     TEXT NOT NULL,
    fim        TEXT                       -- NULL = assinatura ativa
);

CREATE TABLE pedidos (
    id                     TEXT PRIMARY KEY,
    cliente_id             TEXT NOT NULL REFERENCES clientes(id),
    restaurante            TEXT NOT NULL,
    data                   TEXT NOT NULL,
    status                 TEXT NOT NULL CHECK (status IN ('entregue', 'cancelado')),
    taxa_entrega_centavos  INTEGER,       -- NULL = dado ausente
    taxa_servico_centavos  INTEGER,       -- NULL = dado ausente
    desconto_centavos      INTEGER NOT NULL DEFAULT 0,
    cupom                  TEXT,
    total_cobrado_centavos INTEGER NOT NULL
);

CREATE TABLE itens_pedido (
    pedido_id               TEXT NOT NULL REFERENCES pedidos(id),
    nome                    TEXT NOT NULL,
    quantidade              INTEGER NOT NULL CHECK (quantidade > 0),
    preco_unitario_centavos INTEGER NOT NULL CHECK (preco_unitario_centavos >= 0),
    entregue                INTEGER NOT NULL DEFAULT 1   -- 0 = cobrado mas não entregue
);

-- Linha do tempo do preço: o que o cliente viu em cada etapa.
CREATE TABLE eventos_preco (
    pedido_id      TEXT NOT NULL REFERENCES pedidos(id),
    ordem          INTEGER NOT NULL,
    etapa          TEXT NOT NULL CHECK (etapa IN ('cardapio', 'carrinho', 'checkout', 'cobrado')),
    valor_centavos INTEGER NOT NULL
);

CREATE TABLE cupons (
    codigo                   TEXT PRIMARY KEY,
    tipo                     TEXT NOT NULL CHECK (tipo IN ('fixo', 'percentual')),
    valor                    INTEGER NOT NULL,
    pedido_minimo_centavos   INTEGER NOT NULL,
    valido_de                TEXT NOT NULL,
    valido_ate               TEXT NOT NULL,
    desconto_maximo_centavos INTEGER
);

CREATE TABLE reembolsos (
    pedido_id      TEXT NOT NULL REFERENCES pedidos(id),
    solicitado_em  TEXT NOT NULL,
    valor_centavos INTEGER NOT NULL,
    pago_em        TEXT                   -- NULL = pendente
);

-- Políticas versionadas: parametros para o código, texto para o LLM citar.
CREATE TABLE politicas (
    tema        TEXT NOT NULL,            -- 'clube' | 'reembolso' | 'taxas' | 'cupons'
    versao      TEXT NOT NULL,
    vigente_de  TEXT NOT NULL,
    vigente_ate TEXT,                     -- NULL = vigente sem data de fim
    parametros  TEXT NOT NULL,            -- JSON
    texto       TEXT NOT NULL,
    PRIMARY KEY (tema, versao)
);

-- Gabarito de cada cenário (usado na avaliação do dia 5).
CREATE TABLE cenarios (
    pedido_id       TEXT PRIMARY KEY REFERENCES pedidos(id),
    titulo          TEXT NOT NULL,
    reclamacao      TEXT NOT NULL,        -- o que o cliente escreve
    status_esperado TEXT NOT NULL,        -- 'explicado' | 'possivel_divergencia' | 'inconclusivo'
    achado_esperado TEXT NOT NULL
);
