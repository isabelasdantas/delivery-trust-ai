"""Tim-Tim: demo em Streamlit (ideia D — uma aba dentro de um app de delivery genérico).

Rodar:  streamlit run app.py

Modos:
- AO VIVO: com GEMINI_API_KEY no .env (ou nos secrets do Streamlit Cloud). Perguntas novas chamam o Gemini,
  com limite por sessão para proteger a cota gratuita.
- DEMO: sem chave (ou MODO_DEMO=1). Só respostas já salvas no cache: as reclamações de exemplo funcionam,
  perguntas novas não.
"""
import json
import html
import os
import sqlite3
import sys
from pathlib import Path

import streamlit as st

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ / "src"))

# No Streamlit Cloud a chave vem dos "secrets"; localmente, do .env (lido pelo llm.py).
try:
    for chave in ("GEMINI_API_KEY", "GEMINI_MODEL"):
        if chave in st.secrets:
            os.environ[chave] = st.secrets[chave]
except Exception:  # sem arquivo de secrets localmente: tudo bem
    pass

from delivery_trust import banco  # noqa: E402
from delivery_trust.agente import analisar  # noqa: E402
from delivery_trust.llm import ClienteLLM, RespostaForaDoCache  # noqa: E402
from delivery_trust.regras import reais, subtotal_centavos  # noqa: E402

# Todo texto que vem do cliente, da IA ou do banco passa por aqui antes de virar HTML
# (unsafe_allow_html): assim ninguém consegue injetar tags ou scripts na página.
esc = html.escape

LIMITE_AO_VIVO = 10  # análises novas por sessão no modo ao vivo
STATUS = {
    "explicado": ("Explicado", "#DCFCE7", "#14532D", "A cobrança está de acordo com as regras."),
    "possivel_divergencia": ("Possível divergência", "#FEF3C7", "#78350F", "Encaminhado para revisão humana."),
    "inconclusivo": ("Inconclusivo", "#F4F4F5", "#3F3F46", "Faltam dados para concluir com segurança."),
}

st.set_page_config(page_title="Tim-Tim · explica sua conta", page_icon="🔎", layout="centered")
st.markdown("""
<style>
.block-container {max-width: 440px; padding-top: 1.2rem; padding-bottom: 3rem;}
footer {visibility: hidden;}
.cartao {background: #FFFFFF; border-radius: 18px; padding: 16px; margin-bottom: 12px; border: 1px solid #EEE;}
.linha {display: flex; justify-content: space-between; font-size: 14px; padding: 2px 0;}
.total {font-weight: 700; font-size: 16px; border-top: 1px solid #E7E5E4; margin-top: 6px; padding-top: 6px;}
.selo {display: inline-block; font-size: 12px; font-weight: 600; padding: 4px 10px; border-radius: 999px;}
.aviso {font-size: 11px; color: #78716C; text-align: center; margin-top: 8px;}
.balao {background: #D7263D; color: #FFF; border-radius: 16px 16px 4px 16px; padding: 10px 14px;
        margin: 0 0 12px auto; max-width: 85%; font-size: 14px;}
.mono {font-family: ui-monospace, monospace; font-size: 12px; color: #44403C;}
</style>
""", unsafe_allow_html=True)


# ---------------- recursos (criados uma vez) ----------------

@st.cache_resource
def conexao():
    if not banco.CAMINHO_BANCO.exists():  # no Streamlit Cloud o banco é gerado na primeira execução
        sys.path.insert(0, str(RAIZ / "data" / "synthetic"))
        import gerar_banco
        gerar_banco.main()
    # O Streamlit roda cada clique numa thread diferente, e esta conexão é compartilhada
    # (cache_resource). check_same_thread=False libera isso; é seguro porque o app só LÊ o banco.
    con = sqlite3.connect(banco.CAMINHO_BANCO, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only = ON")
    return con


def modo_demo() -> bool:
    return os.getenv("MODO_DEMO") == "1" or not os.getenv("GEMINI_API_KEY")


@st.cache_resource
def cliente_llm(demo: bool):
    return ClienteLLM(somente_cache=demo)


con = conexao()
estado = st.session_state
estado.setdefault("tela", "pedidos")
estado.setdefault("pedido_id", None)
estado.setdefault("resultado", None)
estado.setdefault("analises_ao_vivo", 0)


def ir(tela, pedido_id=None):
    estado.tela = tela
    if pedido_id:
        estado.pedido_id = pedido_id
    estado.resultado = None


# ---------------- barra lateral: sobre o projeto ----------------

with st.sidebar:
    st.markdown("### Sobre o Tim-Tim")
    st.write("Protótipo de estudo: um agente de IA que explica cobranças de delivery. "
             "O LLM entende e explica; **todas as contas são feitas por código**.")
    clientes = {r["id"]: r["nome"] for r in con.execute("SELECT * FROM clientes")}
    cliente_id = st.selectbox("Você está logado como", list(clientes),
                              format_func=lambda c: f"{clientes[c]} ({c})", index=1, key="cliente")
    st.caption("Modo: **demonstração** (respostas salvas)" if modo_demo() else
               f"Modo: **ao vivo** · {LIMITE_AO_VIVO - estado.analises_ao_vivo} análises restantes")
    st.markdown("---")
    st.caption("Dados, pedidos e políticas fictícios. Projeto independente, sem relação com nenhuma empresa.")

# Trocar de cliente volta para a lista (a sessão define o que cada um pode ver).
if estado.get("cliente_anterior") != cliente_id:
    estado.cliente_anterior = cliente_id
    ir("pedidos")


# ---------------- telas ----------------

def tela_pedidos():
    st.markdown("## Pedidos")
    pedidos = con.execute("SELECT id FROM pedidos WHERE cliente_id = ? ORDER BY data DESC", (cliente_id,)).fetchall()
    for (pid,) in pedidos:
        p = banco.buscar_pedido(con, pid, cliente_id)
        situacao = "Cancelado" if p.status == "cancelado" else "Entregue"
        st.markdown(f"""<div class="cartao"><b>{esc(p.restaurante)}</b><br>
            <span style="font-size:13px;color:#57534E">{situacao} · {p.data:%d/%m} · Pedido #{esc(p.id)}</span>
            <div class="linha total"><span>Total</span><span>{reais(p.total_cobrado_centavos)}</span></div>
            </div>""", unsafe_allow_html=True)
        st.button("Ver pedido", key=f"ver_{pid}", on_click=ir, args=("pedido", pid), use_container_width=True)


def tela_pedido():
    p = banco.buscar_pedido(con, estado.pedido_id, cliente_id)
    st.button("← Pedidos", on_click=ir, args=("pedidos",))
    st.markdown(f"## Pedido #{p.id}")
    linhas = "".join(
        f'<div class="linha"><span>{i.quantidade}× {esc(i.nome)}{"" if i.entregue else " (não entregue)"}</span>'
        f'<span>{reais(i.quantidade * i.preco_unitario_centavos)}</span></div>' for i in p.itens)
    taxa = lambda v: reais(v) if v is not None else "—"  # noqa: E731
    cupom = f'<div class="linha"><span>Cupom {esc(p.cupom)}</span><span>− {reais(p.desconto_centavos)}</span></div>' \
        if p.cupom else ""
    st.markdown(f"""<div class="cartao"><b>{esc(p.restaurante)}</b><br>
        <span style="font-size:13px;color:#57534E">{esc(p.status.capitalize())} · {p.data:%d/%m/%Y}</span></div>
        <div class="cartao">{linhas}
        <div class="linha" style="color:#57534E"><span>Taxa de entrega</span><span>{taxa(p.taxa_entrega_centavos)}</span></div>
        <div class="linha" style="color:#57534E"><span>Taxa de serviço</span><span>{taxa(p.taxa_servico_centavos)}</span></div>
        {cupom}
        <div class="linha total"><span>Total</span><span>{reais(p.total_cobrado_centavos)}</span></div></div>""",
                unsafe_allow_html=True)
    st.button("🔎  Entender minha cobrança com o Tim-Tim", type="primary", use_container_width=True,
              on_click=ir, args=("timtim",))


def tela_timtim():
    p = banco.buscar_pedido(con, estado.pedido_id, cliente_id)
    st.button("← Voltar ao pedido", on_click=ir, args=("pedido",))
    st.markdown(f"## Tim-Tim\n<span style='font-size:13px;color:#57534E'>Pedido #{esc(p.id)} · {esc(p.restaurante)} · "
                f"{reais(p.total_cobrado_centavos)}</span>", unsafe_allow_html=True)
    exemplo = con.execute("SELECT reclamacao FROM cenarios WHERE pedido_id = ?", (p.id,)).fetchone()
    texto = st.text_area("Qual é a sua dúvida sobre a cobrança?", value=exemplo[0] if exemplo else "",
                         height=90, max_chars=400)
    if modo_demo():
        st.caption("Modo demonstração: use a dúvida de exemplo já preenchida.")

    if st.button("Perguntar ao Tim-Tim", type="primary", use_container_width=True) and texto.strip():
        if not modo_demo() and estado.analises_ao_vivo >= LIMITE_AO_VIVO:
            st.warning("Limite de análises desta sessão atingido. Obrigada por testar!")
            return
        with st.spinner("O Tim-Tim está conferindo tim-tim por tim-tim…"):
            try:
                llm = cliente_llm(modo_demo())
                antes = llm.chamadas_reais
                estado.resultado = (texto, analisar(texto.strip(), p.id, cliente_id, llm, con))
                estado.analises_ao_vivo += llm.chamadas_reais > antes
            except RespostaForaDoCache:
                st.info("No modo demonstração só funcionam as dúvidas de exemplo. "
                        "Volte o texto ao original ou rode o projeto com sua chave do Gemini.")
                return
            except Exception:
                st.error("O serviço de IA está ocupado agora. Tente de novo em alguns segundos.")
                return

    if estado.resultado:
        pergunta, r = estado.resultado
        rotulo, fundo, cor, nota = STATUS.get(r.status, STATUS["inconclusivo"])
        st.markdown(f"""<div class="balao">{esc(pergunta)}</div>
            <div class="cartao"><span class="selo" style="background:{fundo};color:{cor}">{rotulo}</span>
            <p style="margin:10px 0 6px;font-size:15px;line-height:1.5">{esc(r.explicacao)}</p>
            <span style="font-size:12px;color:#57534E">{nota}</span></div>""", unsafe_allow_html=True)
        with st.expander(f"Como o Tim-Tim conferiu ({len(r.passos)} ferramentas · {r.chamadas_llm} chamadas ao LLM)"):
            for i, passo in enumerate(r.passos, 1):
                st.markdown(f"**{i}. `{esc(passo['ferramenta'])}`** <span class='mono'>{esc(str(passo['argumentos']))}</span>",
                            unsafe_allow_html=True)
                st.code(json.dumps(passo["resultado"], ensure_ascii=False, indent=1), language="json")
            st.caption("Nenhum valor foi calculado pela IA: as contas vêm das regras em Python.")


{"pedidos": tela_pedidos, "pedido": tela_pedido, "timtim": tela_timtim}[estado.tela]()
st.markdown('<div class="aviso">Tim-Tim · protótipo independente · dados fictícios</div>', unsafe_allow_html=True)
