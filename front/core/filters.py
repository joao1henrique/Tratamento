"""Barra de filtros do topo, desenhada uma vez no app.py e persistente entre as seções (st.session_state)."""
import streamlit as st

from core.queries import ANO_MAX, ANO_MIN

# Códigos fixos do Novo CAGED (os mesmos de dim_sexo / dim_raca_cor). "Não identificado" (9) fica de fora dos botões,
# mas entra nos totais quando nenhum grupo está marcado, para os números baterem com os oficiais.
SEXOS = {3: "Mulheres", 1: "Homens"}
RACAS = {1: "Brancas", 2: "Pretas", 3: "Pardas", 4: "Amarelas", 5: "Indígenas", 6: "Não informada"}
REGIOES = ["Norte", "Nordeste", "Centro-Oeste", "Sudeste", "Sul"]

PADROES = {"f_anos": (ANO_MIN, ANO_MAX), "f_regioes": [], "f_sexos": [], "f_racas": []}
# Seleções feitas por clique dentro das seções (setor, UF): também são limpas pelo botão
SELECOES = {"setor_foco": None, "uf_foco": None}


def _limpar():
    # Gravar o padrão (e não apagar a chave): só assim o navegador também desmarca os botões
    st.session_state.update({**PADROES, **SELECOES})


def atuais():
    """Filtros ativos como dicionário de tuplas (parâmetros simples para o cache das consultas)."""
    ini, fim = st.session_state.get("f_anos", PADROES["f_anos"])
    return {"ano_ini": ini, "ano_fim": fim, "regioes": tuple(st.session_state.get("f_regioes", ())),
            "sexos": tuple(st.session_state.get("f_sexos", ())), "racas": tuple(st.session_state.get("f_racas", ()))}


def resumo(f):
    """'2023–2025 · Nordeste · Mulheres' (só o que está ativo)."""
    partes = [f"{f['ano_ini']}–{f['ano_fim']}" if f["ano_ini"] != f["ano_fim"] else str(f["ano_ini"])]
    partes.append(", ".join(f["regioes"]) if f["regioes"] else "Brasil")
    if f["sexos"]:
        partes.append(" e ".join(SEXOS[s] for s in f["sexos"]))
    if f["racas"]:
        partes.append(", ".join(RACAS[r] for r in f["racas"]))
    return " · ".join(partes)


def barra(metodologia):
    """Desenha a barra de filtros. `metodologia` é a função que preenche o popover 'Como ler estes dados'."""
    # A barra é desenhada em toda seção (no app.py), então os filtros persistem sozinhos. As seleções por clique
    # (setor, UF) são lidas antes do widget da seção existir, por isso ganham um valor inicial.
    for chave, padrao in SELECOES.items():
        st.session_state.setdefault(chave, padrao)

    with st.container(border=True):
        c1, c2 = st.columns([2, 3], gap="large")
        # value= é obrigatório: sem ele o Streamlit trata o slider como valor único e quebra o intervalo no 2º clique
        c1.select_slider("Período", options=list(range(ANO_MIN, ANO_MAX + 1)), value=PADROES["f_anos"], key="f_anos")
        c2.pills("Região", REGIOES, selection_mode="multi", default=[], key="f_regioes",
                 help="Nenhuma marcada = Brasil inteiro.")
        c3, c4 = st.columns([2, 3], gap="large")
        c3.pills("Sexo", list(SEXOS), format_func=SEXOS.get, selection_mode="multi", default=[], key="f_sexos",
                 help="Nenhum marcado = todos, inclusive “Não identificado”.")
        c4.pills("Raça/cor", list(RACAS), format_func=RACAS.get, selection_mode="multi", default=[], key="f_racas",
                 help="Nenhuma marcada = todas, inclusive “Não identificado”.")

        f = atuais()
        c5, c6, c7 = st.columns([6, 1.3, 1.7], vertical_alignment="center")
        c5.markdown(f"**Filtros:** {resumo(f)}")
        c6.button("Limpar filtros", on_click=_limpar, width="stretch")
        # Execução preguiçosa: o card de validação (varre as duas tabelas fato) só roda com o popover aberto
        popover = c7.popover("Como ler estes dados", width="stretch", key="metodologia", on_change="rerun")
        if popover.open:
            with popover:
                metodologia()
    return f


def aviso(f, ignorados, motivo):
    """Aviso discreto quando um filtro ativo não se aplica à seção."""
    nomes = {"sexos": "sexo", "racas": "raça/cor", "regioes": "região"}
    ativos = [nomes[k] for k in ignorados if f[k]]
    if ativos:
        st.caption(f"O filtro de {' e '.join(ativos)} não se aplica aqui: {motivo}.")
