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

from delivery_trust.regras import verificar_cupom  # noqa: E402

LIMITE_AO_VIVO = 10  # análises novas por sessão no modo ao vivo
VERMELHO = "#D7263D"
STATUS = {
    "explicado": ("Explicado", "#DCFCE7", "#14532D"),
    "possivel_divergencia": ("Possível divergência", "#FEF3C7", "#78350F"),
    "inconclusivo": ("Inconclusivo", "#F4F4F5", "#3F3F46"),
}
NOME_POLITICA = {"clube": "Política do Clube", "cupons": "Política de cupons",
                 "reembolso": "Política de reembolso", "taxas": "Política de taxas"}
TEMA_DA_FERRAMENTA = {"verificar_clube": "clube", "verificar_cupom": "cupons",
                      "verificar_reembolso": "reembolso", "conferir_total": "taxas"}
e = html.escape  # todo texto vindo do usuário, da IA ou do banco passa por aqui antes de virar HTML


def icone(caminho, tam=22, cor="currentColor", traco=2):
    return (f'<svg width="{tam}" height="{tam}" viewBox="0 0 24 24" fill="none" stroke="{cor}" '
            f'stroke-width="{traco}" aria-hidden="true">{caminho}</svg>')


LUPA = '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>'
SACOLA = '<path d="M3 11h18l-2 7H5z"/><path d="M7 11V8a5 5 0 0 1 10 0v3"/>'
VOLTAR = '<path d="M15 18l-6-6 6-6"/>'
SETA = '<path d="M9 6l6 6-6 6"/>'
ABAS = [("inicio", "Início", '<path d="M3 11l9-7 9 7v9H3z"/>'),
        ("busca", "Busca", LUPA),
        ("pedidos", "Pedidos", '<path d="M6 3h12v18l-3-2-3 2-3-2-3 2z"/>'),
        ("timtim", "Tim-Tim", '<path d="M5 3h14v18l-3-2-2 2-2-2-2 2-2-2-3 2z"/><path d="M9 8h6M9 12h6"/>'),
        ("perfil", "Perfil", '<circle cx="12" cy="8" r="4"/><path d="M4 21c1-4 4-6 8-6s7 2 8 6"/>')]

st.set_page_config(page_title="Tim-Tim · explica sua conta", page_icon="🔎", layout="centered",
                   initial_sidebar_state="collapsed")
st.markdown(f"""
<style>
/* página e "celular" */
[data-testid="stAppViewContainer"] {{background: #E7E5E4;}}
header[data-testid="stHeader"], footer, [data-testid="stSidebarCollapsedControl"] {{display: none;}}
[data-testid="stAppViewContainer"] > section, [data-testid="stMain"] {{overflow: hidden;}}
.block-container {{max-width: 400px; background: #F7F7F7; border-radius: 36px; border: 8px solid #1C1917;
  margin: 24px auto; padding: 18px 16px 0 !important; height: min(860px, calc(100vh - 48px));
  overflow-y: auto; scrollbar-width: none;}}
.block-container [data-testid="stVerticalBlock"] {{gap: 12px;}}
/* o Streamlit põe margem negativa embaixo de cada markdown: zerar para os cartões não se sobreporem */
.block-container [data-testid="stMarkdownContainer"] {{margin-bottom: 0 !important;}}
.block-container [data-testid="stMarkdownContainer"] p {{margin: 0;}}
/* elementos do desenho */
.topo {{display: flex; align-items: center; gap: 12px; height: 40px; pointer-events: none;}}
.topo h1 {{font-size: 18px !important; font-weight: 700; margin: 0; padding: 0; line-height: 1.2;}}
.topo .sub {{font-size: 12px; color: #57534E;}}
.avatar {{width: 36px; height: 36px; border-radius: 50%; background: {VERMELHO}; display: flex;
  align-items: center; justify-content: center; flex-shrink: 0;}}
.cartao {{background: #FFFFFF; border-radius: 18px; padding: 16px;}}
.restaurante {{display: flex; gap: 12px; align-items: center; height: 88px; box-sizing: border-box;}}
.icone {{width: 56px; height: 56px; border-radius: 14px; background: #FEE2E2; display: flex;
  align-items: center; justify-content: center; flex-shrink: 0;}}
.linha {{display: flex; justify-content: space-between; font-size: 14px; padding: 3px 0;}}
.cinza {{color: #57534E;}}
.total {{font-weight: 700; font-size: 16px; border-top: 1px solid #E7E5E4; margin-top: 6px; padding-top: 8px;}}
.link-timtim {{background: #FFFFFF; border: 2px solid {VERMELHO}; border-radius: 18px; padding: 14px 16px;
  display: flex; align-items: center; gap: 12px; height: 84px; box-sizing: border-box;}}
.selo {{display: inline-block; font-size: 12px; font-weight: 600; padding: 5px 10px; border-radius: 999px;}}
.balao-cliente {{background: {VERMELHO}; color: #FFF; border-radius: 16px 16px 4px 16px; padding: 10px 14px;
  margin-left: auto; max-width: 85%; width: fit-content; font-size: 14px; line-height: 1.45;}}
.balao-timtim {{background: #FFFFFF; border-radius: 16px 16px 16px 4px; padding: 10px 14px; max-width: 85%;
  width: fit-content; font-size: 14px; line-height: 1.45;}}
.conta {{font-family: ui-monospace, "JetBrains Mono", monospace; font-size: 13px; background: #FAFAF9;
  border-radius: 12px; padding: 12px; margin-top: 12px;}}
.alerta {{color: #92400E;}}
.nota {{font-size: 13px; color: #44403C; background: #FEF2F2; border-radius: 10px; padding: 10px 12px;
  margin-top: 12px; line-height: 1.45;}}
.trilha {{font-family: ui-monospace, monospace; font-size: 12px; color: #44403C; line-height: 1.8;}}
.aviso {{font-size: 11px; color: #78716C; text-align: center;}}
.nav {{display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); height: 64px; background: #FFFFFF;
  border-top: 1px solid #E7E5E4; font-size: 11px; color: #57534E; margin: 0 -16px;}}
.nav div {{display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px;}}
.nav .ativa {{color: #B3192E; font-weight: 600;}}
/* botões normais */
.stButton button {{border-radius: 14px; min-height: 48px;}}
.stButton button[kind="primary"] {{background: {VERMELHO}; border-color: {VERMELHO}; color: #FFF;}}
.st-key-voltar {{height: 0;}}
.st-key-voltar button {{position: relative; top: 2px; width: 32px; min-height: 40px; padding: 0; border: 0;
  background: transparent; z-index: 2;}}
.st-key-voltar button p {{font-size: 0;}}
.st-key-sugestao button {{border: 1px solid {VERMELHO}; color: #B3192E; background: #FFF; border-radius: 999px;
  min-height: 40px; font-size: 13px; text-align: left;}}
.st-key-acoes [data-testid="stHorizontalBlock"], .st-key-rodape [data-testid="stHorizontalBlock"]
  {{flex-wrap: nowrap !important;}}
.st-key-acoes [data-testid="stColumn"] {{min-width: 0 !important; flex: 1 1 0 !important;}}
/* botões INVISÍVEIS por cima dos cartões (o desenho aparece, o clique funciona) */
[class*="st-key-ver_"], .st-key-entender {{margin-top: -100px;}}
[class*="st-key-ver_"] button {{height: 88px; opacity: 0;}}
.st-key-entender {{margin-top: -96px;}}
.st-key-entender button {{height: 84px; opacity: 0;}}
/* rodapé: barra de 5 abas fixa embaixo da "tela" */
.block-container *:has(> .st-key-rodape) {{position: sticky; bottom: 0; z-index: 5; margin-top: auto;}}
/* a coluna principal ocupa a tela toda, para as abas ficarem sempre no fim (como num app) */
.block-container [data-testid="stVerticalBlock"]:not([data-testid="stVerticalBlock"] [data-testid="stVerticalBlock"])
  {{min-height: calc(min(860px, 100vh - 48px) - 40px);}}
.st-key-rodape {{gap: 8px !important; background: #F7F7F7; padding-top: 6px;}}
.st-key-rodape [data-testid="stHorizontalBlock"] {{margin-top: -64px; gap: 0;}}
.st-key-rodape [data-testid="stColumn"] {{min-width: 0 !important; width: 20% !important; flex: 1 1 0 !important;}}
.st-key-rodape button {{height: 64px; opacity: 0;}}
/* caixa de mensagem do chat */
[data-testid="stChatInput"] {{border-radius: 14px; min-height: 0 !important;}}
[data-testid="stChatInput"] textarea {{min-height: 24px !important; max-height: 72px;}}
[data-testid="stChatInput"] > div {{padding: 6px 6px 6px 14px !important; align-items: center;}}
[data-testid="stChatInputSubmitButton"] {{height: 38px !important; width: 38px !important; min-height: 0 !important;
  align-self: center; background: {VERMELHO} !important; color: #FFF !important; border-radius: 10px;}}
[data-testid="stChatInputSubmitButton"] svg {{fill: #FFF; color: #FFF;}}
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
for k, v in {"tela": "pedidos", "pedido_id": None, "conversas": {}, "analises_ao_vivo": 0,
             "cliente": "C02", "rolar": False}.items():
    estado.setdefault(k, v)
cliente_id = estado.cliente


def ir(tela, pedido_id=None):
    estado.tela = tela
    if pedido_id:
        estado.pedido_id = pedido_id


def so_na_demo():
    st.toast("Esta parte do app não faz parte do protótipo.")


def topo(titulo, sub="", avatar=False, voltar=None):
    if voltar:
        st.button("Voltar", key="voltar", on_click=ir, args=(voltar,))
    seta = icone(VOLTAR, 24, "#1C1917") if voltar else ""
    av = f'<div class="avatar">{icone(LUPA, 18, "#FFFFFF")}</div>' if avatar else ""
    sub_html = f'<div class="sub">{e(sub)}</div>' if sub else ""
    st.markdown(f'<div class="topo">{seta}{av}'
                f'<div><h1>{e(titulo)}</h1>{sub_html}</div></div>', unsafe_allow_html=True)


def cartao_restaurante(p):
    situacao = "Cancelado" if p.status == "cancelado" else "Entregue"
    return (f'<div class="cartao restaurante"><div class="icone">{icone(SACOLA, 28, "#8B1424", 1.8)}</div>'
            f'<div style="flex:1"><div style="font-weight:600;font-size:16px">{e(p.restaurante)}</div>'
            f'<div style="font-size:13px;color:#57534E">{situacao} · {p.data:%d/%m} · #{e(p.id)}</div></div>'
            f'<b>{reais(p.total_cobrado_centavos)}</b></div>')


# ---------------- telas ----------------

def tela_pedidos():
    topo("Pedidos", "Seus pedidos recentes")
    for (pid,) in con.execute("SELECT id FROM pedidos WHERE cliente_id = ? ORDER BY data DESC", (cliente_id,)):
        st.markdown(cartao_restaurante(banco.buscar_pedido(con, pid, cliente_id)), unsafe_allow_html=True)
        st.button(f"Abrir pedido {pid}", key=f"ver_{pid}", on_click=ir, args=("pedido", pid),
                  use_container_width=True)
    sobre_a_demo()


def sobre_a_demo():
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


def tela_pedido():
    p = banco.buscar_pedido(con, estado.pedido_id, cliente_id)
    topo(f"Pedido #{p.id}", voltar="pedidos")
    st.markdown(cartao_restaurante(p), unsafe_allow_html=True)
    itens = "".join(
        f'<div class="linha"><span>{i.quantidade}× {e(i.nome)}{"" if i.entregue else " (não entregue)"}</span>'
        f'<span>{reais(i.quantidade * i.preco_unitario_centavos)}</span></div>' for i in p.itens)
    taxa = lambda v: reais(v) if v is not None else "não informado"  # noqa: E731
    cupom = (f'<div class="linha cinza"><span>Cupom {e(p.cupom)}</span><span>{reais(p.desconto_centavos)}</span></div>'
             if p.cupom else "")
    st.markdown(f"""<div class="cartao">{itens}
        <div class="linha cinza"><span>Taxa de entrega</span><span>{taxa(p.taxa_entrega_centavos)}</span></div>
        <div class="linha cinza"><span>Taxa de serviço</span><span>{taxa(p.taxa_servico_centavos)}</span></div>
        {cupom}<div class="linha total"><span>Total</span><span>{reais(p.total_cobrado_centavos)}</span></div></div>""",
                unsafe_allow_html=True)
    st.markdown(f"""<div class="link-timtim"><div class="avatar" style="width:40px;height:40px">
        {icone(LUPA, 20, "#FFFFFF")}</div><div style="flex:1"><div style="font-weight:700;font-size:15px">
        Entender minha cobrança</div><div style="font-size:12px;color:#57534E;line-height:1.35">O Tim-Tim confere tudo tim-tim
        por tim-tim</div></div>{icone(SETA, 20, "#B3192E")}</div>""", unsafe_allow_html=True)
    st.button("Entender minha cobrança", key="entender", on_click=ir, args=("timtim",), use_container_width=True)
    with st.container(key="acoes"):
        a, b = st.columns(2)
        a.button("Ajuda", on_click=so_na_demo, use_container_width=True)
        b.button("Pedir de novo", type="primary", on_click=so_na_demo, use_container_width=True)


def conta_e_regra(p, r):
    """Mini-recibo e regra citada, montados com valores do CÓDIGO (banco + ferramentas), nunca do texto da IA."""
    linhas = [(f"{i.nome}" + (f" × {i.quantidade}" if i.quantidade > 1 else ""),
               reais(i.quantidade * i.preco_unitario_centavos), "") for i in p.itens]
    if p.taxa_entrega_centavos is not None:
        linhas.append(("Entrega + serviço", reais(p.taxa_entrega_centavos + (p.taxa_servico_centavos or 0)), ""))
    deveria = None
    temas = [x["resultado"]["tema"] for x in r.passos
             if x["ferramenta"] == "consultar_politica" and "tema" in x["resultado"]]
    for passo in r.passos:
        res, nome = passo["resultado"], passo["ferramenta"]
        if nome in TEMA_DA_FERRAMENTA and nome != "conferir_total":
            temas.append(TEMA_DA_FERRAMENTA[nome])
        if nome == "verificar_cupom" and res.get("divergencia"):
            esperado = verificar_cupom(p, banco.buscar_cupom(con, p.cupom)).desconto_esperado_centavos
            linhas += [("Cupom (esperado)", f"− {reais(esperado)}", "alerta"),
                       ("Cupom (aplicado)", reais(p.desconto_centavos), "alerta")]
            deveria = p.total_cobrado_centavos - (esperado - p.desconto_centavos)
        if nome == "verificar_clube" and res.get("divergencia"):
            linhas.append(("Entrega (Clube: grátis)", reais(p.taxa_entrega_centavos), "alerta"))
            deveria = p.total_cobrado_centavos - p.taxa_entrega_centavos
        if nome == "verificar_reembolso" and res.get("status") not in (None, "sem_reembolso"):
            linhas.append((f"Reembolso ({res['dias_decorridos']} de {res['prazo_dias']} dias)", res["valor"],
                           "alerta" if res.get("divergencia") else ""))
    linhas.append(("Deveria ser", reais(deveria), "total") if deveria is not None
                  else ("Total cobrado", reais(p.total_cobrado_centavos), "total"))
    conta = '<div class="conta">' + "".join(
        f'<div class="linha {c}"><span>{e(a)}</span><span>{e(b)}</span></div>' for a, b, c in linhas) + "</div>"
    tema = temas[0] if temas else "taxas"
    politica = banco.buscar_politica_vigente(con, tema, p.data)
    regra = f"{NOME_POLITICA[tema]} {politica['versao']} (fictícia)" if politica else ""
    return conta, regra


def analisar_pergunta(p, texto):
    if not modo_demo() and estado.analises_ao_vivo >= LIMITE_AO_VIVO:
        st.warning("Limite de análises desta sessão atingido. Obrigada por testar!")
        return
    with st.spinner("O Tim-Tim está conferindo tim-tim por tim-tim…"):
        try:
            llm = cliente_llm(modo_demo())
            antes = llm.chamadas_reais
            r = analisar(texto, p.id, cliente_id, llm, con)
            estado.conversas.setdefault(p.id, []).append((texto, r))
            estado.rolar = True  # leva a tela até a resposta nova
            estado.analises_ao_vivo += llm.chamadas_reais > antes
        except RespostaForaDoCache:
            st.info("No modo demonstração só funciona a dúvida de exemplo deste pedido (o botão acima).")
            return
        except Exception:
            st.error("O serviço de IA está ocupado agora. Tente de novo em alguns segundos.")
            return
    st.rerun()


def tela_timtim():
    if not estado.pedido_id:  # aba aberta sem pedido escolhido
        topo("Tim-Tim", "Explica sua conta tim-tim por tim-tim", avatar=True)
        st.markdown('<div class="balao-timtim">Oi! Sou o Tim-Tim. Escolha um pedido para eu conferir.</div>',
                    unsafe_allow_html=True)
        for (pid,) in con.execute("SELECT id FROM pedidos WHERE cliente_id = ? ORDER BY data DESC", (cliente_id,)):
            st.markdown(cartao_restaurante(banco.buscar_pedido(con, pid, cliente_id)), unsafe_allow_html=True)
            st.button(f"Conferir pedido {pid}", key=f"ver_{pid}", on_click=ir, args=("timtim", pid),
                      use_container_width=True)
        return

    p = banco.buscar_pedido(con, estado.pedido_id, cliente_id)
    topo("Tim-Tim", f"Pedido #{p.id} · {p.restaurante}", avatar=True, voltar="pedido")
    exemplo = con.execute("SELECT reclamacao FROM cenarios WHERE pedido_id = ?", (p.id,)).fetchone()

    st.markdown('<div class="balao-timtim">Oi! Sou o Tim-Tim. Me conte o que não bateu na conta deste '
                'pedido que eu confiro tim-tim por tim-tim.</div>', unsafe_allow_html=True)
    conversa = estado.conversas.get(p.id, [])
    for pergunta, r in conversa:
        rotulo, fundo, cor = STATUS.get(r.status, STATUS["inconclusivo"])
        conta, regra = conta_e_regra(p, r)
        nota = {"possivel_divergencia": "Encaminhei para revisão humana com todos os detalhes.",
                "inconclusivo": "Não consegui confirmar isso pela cobrança deste pedido. "
                                "Encaminhei para atendimento humano."}.get(r.status, "")
        if regra and r.status != "inconclusivo":
            nota = (nota + " " if nota else "") + f"Regra usada: {regra}."
        st.markdown(f"""<div class="balao-cliente">{e(pergunta)}</div>""", unsafe_allow_html=True)
        st.markdown(f"""<div class="cartao"><span class="selo" style="background:{fundo};color:{cor}">{rotulo}</span>
            <p style="margin:10px 0 0;font-size:15px;line-height:1.5">{e(r.explicacao)}</p>
            {conta}{f'<div class="nota">{e(nota)}</div>' if nota else ''}</div>""", unsafe_allow_html=True)
        with st.expander("Como o Tim-Tim conferiu"):
            st.markdown('<div class="trilha">' + " → ".join(e(x["ferramenta"]) for x in r.passos) + "</div>",
                        unsafe_allow_html=True)
            st.caption(f"{r.chamadas_llm} chamadas ao LLM · nenhum valor foi calculado pela IA.")
            for i, passo in enumerate(r.passos, 1):
                st.markdown(f"**{i}. `{passo['ferramenta']}`**")
                st.code(json.dumps(passo["resultado"], ensure_ascii=False, indent=1), language="json",
                        wrap_lines=True)
    if not conversa and exemplo:
        if st.button(exemplo[0], key="sugestao", use_container_width=True):
            analisar_pergunta(p, exemplo[0])

    st.markdown('<div class="aviso">Protótipo independente · dados fictícios</div>', unsafe_allow_html=True)


{"pedidos": tela_pedidos, "pedido": tela_pedido, "timtim": tela_timtim}[estado.tela]()

if estado.rolar:
    estado.rolar = False
    # Script fixo (sem texto do usuário ou da IA): rola a "tela" do celular até a resposta nova.
    st.iframe("<script>setTimeout(() => { const t = window.parent.document.querySelector('.block-container');"
              " if (t) t.scrollTo({top: t.scrollHeight, behavior: 'smooth'}); }, 300);</script>", height=1)

# ---------------- barra de 5 abas, fixa embaixo (como na ideia D) ----------------
ativa = "timtim" if estado.tela == "timtim" else "pedidos"
with st.container(key="rodape"):
    if estado.tela == "timtim" and estado.pedido_id:  # caixa de mensagem do chat, logo acima das abas
        texto = st.chat_input("Escreva sua dúvida sobre o pedido…", max_chars=400)
        if texto and texto.strip():
            analisar_pergunta(banco.buscar_pedido(con, estado.pedido_id, cliente_id), texto.strip())
    st.markdown('<div class="nav">' + "".join(
        f'<div class="{"ativa" if k == ativa else ""}">{icone(svg)}{rotulo}</div>' for k, rotulo, svg in ABAS)
        + "</div>", unsafe_allow_html=True)
    colunas = st.columns(5)
    acoes = {"pedidos": lambda: (estado.update(pedido_id=None), ir("pedidos")),
             "timtim": lambda: ir("timtim")}
    for col, (k, rotulo, _) in zip(colunas, ABAS):
        col.button(rotulo, key=f"aba_{k}", on_click=acoes.get(k, so_na_demo), use_container_width=True)
