"""Dia 1 — A dor em números.

Lê um ou mais CSVs de dados abertos do Consumidor.gov.br, filtra apps de delivery
e calcula quanto das reclamações é sobre preço, cobrança, cupom e benefício.

Uso: python analise_reclamacoes.py arquivo1.csv [arquivo2.csv ...]
"""
import re
import sys
import unicodedata

import pandas as pd

DELIVERY = r"ifood|rappi|ze delivery|aiqfome|99|keeta|uber eats|james delivery"

# A 99 também é app de corrida: para ela, só contam reclamações ligadas a comida/delivery.
EH_COMIDA = r"aliment|delivery|restaurante|comida|pedido|entrega|food"

# Palavras que indicam o tema "preço/cobrança/cupom/benefício" no problema relatado.
TEMA_PRECO = (
    r"cobran|valor|preco|taxa|cupom|desconto|promoc|oferta|clube|assinatura|"
    r"reembolso|estorno|pagamento|fatura|debito"
)


def normalizar(texto: str) -> str:
    """Minúsculas, sem acento e com '_' no lugar de espaços (para nomes de coluna e busca)."""
    texto = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return re.sub(r"\W+", "_", texto.strip().lower()).strip("_")


def ler(caminho: str) -> pd.DataFrame:
    """Os arquivos do governo variam em separador e encoding; tenta as combinações comuns."""
    for enc in ("utf-8", "latin-1"):
        try:
            df = pd.read_csv(caminho, sep=None, engine="python", encoding=enc, dtype=str)
            df.columns = [normalizar(c) for c in df.columns]
            return df
        except UnicodeDecodeError:
            continue
    raise ValueError(f"Não consegui ler {caminho}")


def main(arquivos: list[str]) -> None:
    df = pd.concat([ler(a) for a in arquivos], ignore_index=True)
    print(f"Total de reclamações nos arquivos: {len(df):,}")
    print("Colunas:", list(df.columns))

    empresa = df["nome_fantasia"].map(normalizar).str.replace("_", " ")
    contexto = (
        df.get("area", "").fillna("") + " " + df.get("assunto", "").fillna("")
    ).map(normalizar)
    eh_99 = empresa.str.contains(r"\b99\b", regex=True)
    filtro = empresa.str.contains(DELIVERY, regex=True) & (
        ~eh_99 | contexto.str.contains(EH_COMIDA, regex=True)
    )
    delivery = df[filtro].copy()
    print(f"\nReclamações contra apps de delivery: {len(delivery):,}")
    print(delivery["nome_fantasia"].value_counts().head(10).to_string())
    for app in ("ifood", "99", "keeta"):
        n = empresa[filtro].str.contains(rf"\b{app}", regex=True).sum()
        print(f"  {app}: {n:,}" + ("  (não aparece na base)" if n == 0 else ""))

    texto = (
        delivery.get("assunto", "").fillna("") + " "
        + delivery.get("grupo_problema", "").fillna("") + " "
        + delivery.get("problema", "").fillna("")
    ).map(normalizar)
    delivery["tema_preco"] = texto.str.contains(TEMA_PRECO, regex=True)

    pct = delivery["tema_preco"].mean() * 100
    print(f"\n>>> NÚMERO 1: {pct:.1f}% das reclamações de delivery envolvem preço/cobrança/cupom/benefício")

    print("\nTop 15 problemas relatados (delivery):")
    print(delivery["problema"].value_counts().head(15).to_string())
    if "grupo_problema" in delivery:
        print("\nPor grupo de problema (%):")
        print((delivery["grupo_problema"].value_counts(normalize=True) * 100).round(1).to_string())

    delivery.to_csv("reclamacoes_delivery.csv", index=False)
    print("\nSalvo: reclamacoes_delivery.csv")


if __name__ == "__main__":
    main(sys.argv[1:])
