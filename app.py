"""Tim-Tim: demo em Streamlit (ideia D — uma aba dentro de um app de delivery genérico).

Rodar:  streamlit run app.py

Modos:
- AO VIVO: com GEMINI_API_KEY no .env (ou nos secrets do Streamlit Cloud). Perguntas novas chamam o Gemini,
  com limite por sessão para proteger a cota gratuita.
- DEMO: sem chave (ou MODO_DEMO=1). Só respostas já salvas no cache: as dúvidas de exemplo funcionam,
  perguntas novas não.
"""
import html
import json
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

LIMITE_AO_VIVO = 10  # análises novas por sessão no modo ao vivo
VERMELHO = "#D7263D"
STATUS = {
    "explicado": ("Explicado", "#DCFCE7", "#14532D"),
    "possivel_divergencia": ("Possível divergência", "#FEF3C7", "#78350F"),
    "inconclusivo": ("Inconclusivo", "#F4F4F5", "#3F3F46"),
}
e = html.escape  # todo texto vindo do usuário, da IA ou do banco passa por aqui antes de virar HTML

# Ícones (SVG de traço, sem emoji)
LUPA = ('<svg width="{t}" height="{t}" viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="2" '
        'aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/></svg>')
SACOLA = ('<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#8B1424" stroke-width="1.8" '
          'aria-hidden="true"><path d="M3 11h18l-2 7H5z"/><path d="M7 11V8a5 5 0 0 1 10 0v3"/></svg>')

st.set_page_config(page_title="Tim-Tim · explica sua conta", page_icon="🔎", layout="centered",
                   initial_sidebar_state="collapsed")
st.markdown(f"""
<style>
/* fundo da página e "celular" no centro */
[data-testid="stAppViewContainer"] {{background: #E7E5E4;}}
header[data-testid="stHeader"], footer, [data-testid="stSidebarCollapsedControl"] {{display: none;}}
.block-container {{max-width: 400px; background: #F7F7F7; border-radius: 36px; border: 8px solid #1C1917;
  margin: 24px auto; padding: 20px 16px 12px !important; min-height: 820px;}}
.block-container [data-testid="stVerticalBlock"] {{gap: 0.6rem;}}
/* blocos visuais da ideia D */
.topo {{display: flex; align-items: center; gap: 10px; margin: 2px 0 6px;}}
.topo h1 {{font-size: 19px !important; font-weight: 700; margin: 0; padding: 0;}}
.sub {{font-size: 12px; color: #57534E;}}
.avatar {{width: 38px; height: 38px; border-radius: 50%; background: {VERMELHO}; display: flex;
  align-items: center; justify-content: center; flex-shrink: 0;}}
.cartao {{background: #FFFFFF; border-radius: 18px; padding: 14px 16px;}}
.restaurante {{display: flex; gap: 12px; align-items: center;}}
.icone {{width: 52px; height: 52px; border-radius: 14px; background: #FEE2E2; display: flex;
  align-items: center; justify-content: center; flex-shrink: 0;}}
.linha {{display: flex; justify-content: space-between; font-size: 14px; padding: 3px 0;}}
.cinza {{color: #57534E;}}
.total {{font-weight: 700; font-size: 16px; border-top: 1px solid #E7E5E4; margin-top: 6px; padding-top: 8px;}}
.selo {{display: inline-block; font-size: 12px; font-weight: 600; padding: 4px 10px; border-radius: 999px;}}
.balao {{background: {VERMELHO}; color: #FFF; border-radius: 16px 16px 4px 16px; padding: 10px 14px;
  margin-left: auto; max-width: 85%; font-size: 14px; line-height: 1.45; width: fit-content;}}
.conta {{font-family: ui-monospace, "JetBrains Mono", monospace; font-size: 13px; background: #FAFAF9;
  border-radius: 12px; padding: 10px 12px; margin-top: 10px;}}
.alerta {{color: #92400E;}}
.nota {{font-size: 13px; color: #44403C; background: #FEF2F2; border-radius: 10px; padding: 10px 12px;
  margin-top: 10px; line-height: 1.45;}}
.trilha {{font-family: ui-monospace, monospace; font-size: 12px; color: #44403C; line-height: 1.8;}}
.aviso {{font-size: 11px; color: #78716C; text-align: center;}}
/* botões */
.stButton button {{border-radius: 14px; min-height: 46px;}}
.stButton button[kind="primary"] {{background: {VERMELHO}; border-color: {VERMELHO};}}
.st-key-entender button {{background: #FFFFFF !important; color: #1C1917 !important;
  border: 2px solid {VERMELHO} !important; border-radius: 18px; min-height: 64px; justify-content: flex-start;
  text-align: left;}}
.st-key-voltar button {{border: 0; background: transparent; padding: 0; min-height: 32px; color: #1C1917;}}
[class*="st-key-ver_"] {{margin-top: -0.6rem;}}
.na-lista {{border-radius: 18px 18px 0 0; padding-bottom: 26px;}}
[class*="st-key-ver_"] button {{border: 0; background: #FFFFFF; color: {VERMELHO}; font-weight: 600;
  border-radius: 0 0 18px 18px; min-height: 40px; border-top: 1px solid #F1F1F1;}}
/* barra de abas */
.st-key-abas {{border-top: 1px solid #E7E5E4; padding-top: 6px; margin-top: 10px;}}
.st-key-abas [data-testid="stHorizontalBlock"] {{flex-wrap: nowrap !important; gap: 0;}}
.st-key-abas [data-testid="stColumn"] {{min-width: 0 !important; width: 50% !important; flex: 1 1 0 !important;}}
.st-key-abas button {{border: 0; background: transparent; min-height: 40px; font-size: 13px; color: #57534E;}}
.st-key-aba_ativa_pedidos button, .st-key-aba_ativa_timtim button {{color: {VERMELHO}; font-weight: 700;}}
</style>
""", unsafe_allow_html=True)


# ---------------- recursos (criados uma vez) ----------------

@st.cache_resource
def conexao():
    if not banco.CAMINHO_BANCO.exists():  # no Streamlit Cloud o banco é gerado na primeira execução
        sys.path.insert(0, str(RAIZ / "data" / "synthetic"))
        import gerar_banco
        gerar_banco.main()
    # O Streamlit atende cada clique numa thread diferente; o app só LÊ o banco, então é seguro.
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
estado.setdefault("cliente", "C02")


def ir(tela, pedido_id=None):
    estado.tela = tela
    if pedido_id:
        estado.pedido_id = pedido_id
    estado.resultado = None


cliente_id = estado.cliente


def topo(titulo, sub="", avatar=False, voltar=None):
    if voltar:
        st.button("‹ Voltar", key="voltar", on_click=ir, args=(voltar,))
    av = f'<div class="avatar">{LUPA.format(t=18, c="#FFFFFF")}</div>' if avatar else ""
    st.markdown(f'<div class="topo">{av}<div><h1>{e(titulo)}</h1><div class="sub">{e(sub)}</div></div></div>',
                unsafe_allow_html=True)


def cartao_restaurante(p, classe=""):
    situacao = "Cancelado" if p.status == "cancelado" else "Entregue"
    return (f'<div class="cartao restaurante {classe}"><div class="icone">{SACOLA}</div><div style="flex:1">'
            f'<b>{e(p.restaurante)}</b><div class="sub">{situacao} · {p.data:%d/%m} · #{e(p.id)}</div></div>'
            f'<b>{reais(p.total_cobrado_centavos)}</b></div>')


# ---------------- telas ----------------

def tela_pedidos():
    topo("Pedidos", "Seus pedidos recentes")
    for (pid,) in con.execute("SELECT id FROM pedidos WHERE cliente_id = ? ORDER BY data DESC", (cliente_id,)):
        p = banco.buscar_pedido(con, pid, cliente_id)
        st.markdown(cartao_restaurante(p, "na-lista"), unsafe_allow_html=True)
        st.button("Ver pedido ›", key=f"ver_{pid}", on_click=ir, args=("pedido", pid), use_container_width=True)


def tela_pedido():
    p = banco.buscar_pedido(con, estado.pedido_id, cliente_id)
    topo(f"Pedido #{p.id}", voltar="pedidos")
    itens = "".join(
        f'<div class="linha"><span>{i.quantidade}× {e(i.nome)}{"" if i.entregue else " (não entregue)"}</span>'
        f'<span>{reais(i.quantidade * i.preco_unitario_centavos)}</span></div>' for i in p.itens)
    taxa = lambda v: reais(v) if v is not None else "não informado"  # noqa: E731
    cupom = (f'<div class="linha cinza"><span>Cupom {e(p.cupom)}</span><span>− {reais(p.desconto_centavos)}</span></div>'
             if p.cupom else "")
    st.markdown(cartao_restaurante(p) + f"""<div class="cartao" style="margin-top:10px">{itens}
        <div class="linha cinza"><span>Taxa de entrega</span><span>{taxa(p.taxa_entrega_centavos)}</span></div>
        <div class="linha cinza"><span>Taxa de serviço</span><span>{taxa(p.taxa_servico_centavos)}</span></div>
        {cupom}<div class="linha total"><span>Total</span><span>{reais(p.total_cobrado_centavos)}</span></div></div>""",
                unsafe_allow_html=True)
    st.button("🔎  **Entender minha cobrança** · o Tim-Tim confere tudo", key="entender",
              on_click=ir, args=("timtim",), use_container_width=True)


def conta_do_pedido(p, r) -> str:
    """Mini-recibo com valores do CÓDIGO (banco + resultados das ferramentas), nunca do texto da IA."""
    linhas = [("Itens", reais(subtotal_centavos(p)), "")]
    if p.taxa_entrega_centavos is not None:
        linhas.append(("Entrega + serviço", reais(p.taxa_entrega_centavos + (p.taxa_servico_centavos or 0)), ""))
    for passo in r.passos:
        res = passo["resultado"]
        if passo["ferramenta"] == "verificar_cupom" and res.get("divergencia"):
            linhas.append(("Cupom (esperado)", f"− {res['desconto_esperado']}", "alerta"))
            linhas.append(("Cupom (aplicado)", res["desconto_aplicado"], "alerta"))
        if passo["ferramenta"] == "verificar_clube" and res.get("divergencia"):
            linhas.append(("Entrega (Clube: grátis)", res["taxa_entrega_cobrada"], "alerta"))
        if passo["ferramenta"] == "verificar_reembolso" and res.get("status") not in (None, "sem_reembolso"):
            linhas.append((f"Reembolso ({res['dias_decorridos']} de {res['prazo_dias']} dias)", res["valor"],
                           "alerta" if res.get("divergencia") else ""))
    linhas.append(("Total cobrado", reais(p.total_cobrado_centavos), "total"))
    return '<div class="conta">' + "".join(
        f'<div class="linha {c}"><span>{e(a)}</span><span>{e(b)}</span></div>' for a, b, c in linhas) + "</div>"


def tela_timtim():
    if not estado.pedido_id:  # aba aberta sem pedido escolhido
        topo("Tim-Tim", "Explica sua conta tim-tim por tim-tim", avatar=True)
        st.markdown('<div class="cartao">Escolha um pedido para o Tim-Tim conferir.</div>', unsafe_allow_html=True)
        for (pid,) in con.execute("SELECT id FROM pedidos WHERE cliente_id = ? ORDER BY data DESC", (cliente_id,)):
            p = banco.buscar_pedido(con, pid, cliente_id)
            st.button(f"#{p.id} · {p.restaurante} · {reais(p.total_cobrado_centavos)}", key=f"tt_{pid}",
                      on_click=ir, args=("timtim", pid), use_container_width=True)
        return

    p = banco.buscar_pedido(con, estado.pedido_id, cliente_id)
    topo("Tim-Tim", f"Pedido #{p.id} · {p.restaurante}", avatar=True, voltar="pedido")
    exemplo = con.execute("SELECT reclamacao FROM cenarios WHERE pedido_id = ?", (p.id,)).fetchone()

    if estado.resultado:
        pergunta, r = estado.resultado
        rotulo, fundo, cor = STATUS.get(r.status, STATUS["inconclusivo"])
        nota = {"possivel_divergencia": "Encaminhei para revisão humana com todos os detalhes.",
                "inconclusivo": "Faltam dados para concluir com segurança. Um atendente vai olhar o caso."}.get(r.status, "")
        st.markdown(f"""<div class="balao">{e(pergunta)}</div>
            <div class="cartao" style="margin:10px 0 8px">
            <span class="selo" style="background:{fundo};color:{cor}">{rotulo}</span>
            <p style="margin:10px 0 0;font-size:15px;line-height:1.5">{e(r.explicacao)}</p>
            {conta_do_pedido(p, r)}
            {f'<div class="nota">{nota}</div>' if nota else ''}</div>""", unsafe_allow_html=True)
        with st.expander("Como o Tim-Tim conferiu"):
            st.markdown('<div class="trilha">' + " → ".join(e(x["ferramenta"]) for x in r.passos) + "</div>",
                        unsafe_allow_html=True)
            st.caption(f"{len(r.passos)} ferramentas · {r.chamadas_llm} chamadas ao LLM · "
                       "nenhum valor foi calculado pela IA.")
            for i, passo in enumerate(r.passos, 1):
                st.markdown(f"**{i}. `{passo['ferramenta']}`**")
                st.code(json.dumps(passo["resultado"], ensure_ascii=False, indent=1), language="json")
        st.button("Fazer outra pergunta", on_click=lambda: estado.update(resultado=None), use_container_width=True)
        return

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
                estado.resultado = (texto.strip(), analisar(texto.strip(), p.id, cliente_id, llm, con))
                estado.analises_ao_vivo += llm.chamadas_reais > antes
            except RespostaForaDoCache:
                st.info("No modo demonstração só funcionam as dúvidas de exemplo. "
                        "Volte o texto ao original ou rode o projeto com sua chave do Gemini.")
                return
            except Exception:
                st.error("O serviço de IA está ocupado agora. Tente de novo em alguns segundos.")
                return
        st.rerun()


{"pedidos": tela_pedidos, "pedido": tela_pedido, "timtim": tela_timtim}[estado.tela]()

# ---------------- barra de abas (como num app) ----------------
with st.container(key="abas"):
    c1, c2 = st.columns(2)
    em_pedidos = estado.tela in ("pedidos", "pedido")
    c1.button("Pedidos", key="aba_ativa_pedidos" if em_pedidos else "aba_pedidos",
              on_click=lambda: (estado.update(pedido_id=None), ir("pedidos")), use_container_width=True)
    c2.button("Tim-Tim", key="aba_ativa_timtim" if not em_pedidos else "aba_timtim",
              on_click=ir, args=("timtim",), use_container_width=True)

with st.expander("Sobre esta demo"):
    st.write("Protótipo de estudo: um agente de IA que explica cobranças de delivery. "
             "O LLM entende e explica; **todas as contas são feitas por código**.")
    clientes = {r["id"]: r["nome"] for r in con.execute("SELECT * FROM clientes")}
    escolhido = st.selectbox("Entrar como (cliente de teste)", list(clientes),
                             index=list(clientes).index(estado.cliente),
                             format_func=lambda c: f"{clientes[c]} ({c})")
    if escolhido != estado.cliente:  # trocar de cliente volta para a lista: a sessão define o que cada um vê
        estado.cliente, estado.pedido_id = escolhido, None
        ir("pedidos")
        st.rerun()
    st.caption("Modo: demonstração (respostas salvas)" if modo_demo() else
               f"Modo: ao vivo · {LIMITE_AO_VIVO - estado.analises_ao_vivo} análises restantes")
st.markdown('<div class="aviso">Tim-Tim · protótipo independente · dados fictícios</div>', unsafe_allow_html=True)
