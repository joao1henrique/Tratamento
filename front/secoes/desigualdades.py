"""Desigualdades: gênero, raça/cor e a interseção dos dois. Quem entra, quem sai e quanto ganha?"""
import plotly.graph_objects as go
import streamlit as st

from core import charts as ch
from core import ui
from core.filters import atuais, aviso
from core.queries import cubo, nivel

PERGUNTA = "Gênero, raça/cor e a interseção dos dois: quem entra, quem sai e quanto ganha?"
# Raças/cores declaradas, na ordem dos gráficos, com a concordância de cada sexo
RACAS = {"branca": ("brancas", "brancos"), "preta": ("pretas", "pretos"), "parda": ("pardas", "pardos"),
         "amarela": ("amarelas", "amarelos"), "indigena": ("indígenas", "indígenas")}
SEXOS = {"mulher": ("Mulheres", 0), "homem": ("Homens", 1)}
PADRAO_A, PADRAO_B = "Mulheres pretas", "Homens brancos"

f = atuais()
# A única consulta da seção: trocar os grupos A e B só seleciona linhas deste resultado
df = cubo(f, [("sexo", "raca"), ("mes", "sexo", "raca"), ("ano", "sexo", "raca")], ignorar=("sexos", "racas"))
todos = nivel(df, f, "sexo", "raca")
todos = todos[todos["sexo"].map(ch.chave).isin(SEXOS) & todos["raca"].map(ch.chave).isin(RACAS)].copy()
if todos.empty:
    st.warning("Nenhum dado para os filtros escolhidos.")
    st.stop()
todos["grupo"] = [f"{SEXOS[ch.chave(s)][0]} {RACAS[ch.chave(r)][SEXOS[ch.chave(s)][1]]}"
                  for s, r in zip(todos["sexo"], todos["raca"])]
GRUPOS = dict(zip(todos["grupo"], zip(todos["sexo"], todos["raca"])))
ordem = [g for s in SEXOS.values() for g in GRUPOS if g.startswith(s[0])]


def comparar(grupo):
    sexo, raca = GRUPOS[grupo]
    return ui.comparacao(df, f, "sexo", "raca", sexo=sexo, raca=raca)


def razao_texto(r):
    return f"{ch.fmt_pct(r, 0)} do salário"


@st.fragment
def secao():
    for chave, padrao in (("grupo_a", PADRAO_A), ("grupo_b", PADRAO_B)):
        if st.session_state.get(chave) not in GRUPOS:
            st.session_state[chave] = padrao if padrao in GRUPOS else ordem[0]
    a, b = st.session_state["grupo_a"], st.session_state["grupo_b"]
    ca, cb = comparar(a), comparar(b)
    va, vb = ca["atual"], cb["atual"]
    razao = va["salario_adm"] / vb["salario_adm"]

    ui.cabecalho(PERGUNTA, f"{a} entram ganhando {razao_texto(razao)} de {b.lower()} "
                           f"({ch.fmt_brl(va['salario_adm'])} contra {ch.fmt_brl(vb['salario_adm'])}) e saem a pedido "
                           f"em {ch.fmt_pct(va['pct_pedido'])} dos casos, contra {ch.fmt_pct(vb['pct_pedido'])}.")
    aviso(f, ("sexos", "racas"), "o comparador abaixo escolhe os grupos")

    s1, s2, s3 = st.columns([2, 2, 3], vertical_alignment="bottom")
    s1.selectbox("Grupo A", ordem, key="grupo_a")
    s2.selectbox("Grupo B", ordem, key="grupo_b")
    s3.caption("Escolha duas combinações de sexo × raça/cor. O padrão compara mulheres pretas e homens brancos, "
               "os extremos da escala salarial.")
    if a == b:
        st.info("Os dois grupos são iguais: escolha grupos diferentes para comparar.")

    c = st.columns(4)
    ui.kpi(c[0], f"Salário de admissão · A ({a})", ca, "salario_adm", ch.fmt_brl)
    ui.kpi(c[1], f"Salário de admissão · B ({b})", cb, "salario_adm", ch.fmt_brl)
    delta = None
    if ca["base"] is not None and cb["base"] is not None:
        antes = ca["base"]["salario_adm"] / cb["base"]["salario_adm"]
        agora = ca["ref"]["salario_adm"] / cb["ref"]["salario_adm"]
        delta = f"{ch.fmt_dec((agora - antes) * 100, 1, True)} p.p. {ca['rotulo']}"
    c[2].metric("Salário de A em % do de B", ch.fmt_pct(razao, 0), delta, border=True,
                help="Salário médio de admissão de A ÷ o de B. 100% = igualdade.",
                chart_data=(ca["anual"]["salario_adm"] / cb["anual"]["salario_adm"]).tolist() if len(ca["anual"]) > 1 else None)
    c[3].metric("Saídas a pedido · A × B", f"{ch.fmt_pct(va['pct_pedido'])} × {ch.fmt_pct(vb['pct_pedido'])}",
                f"{ch.fmt_dec((va['pct_pedido'] - vb['pct_pedido']) * 100, 1, True)} p.p. (A − B)", delta_color="off",
                border=True, help="Desligamentos a pedido ÷ total de desligamentos de cada grupo.")
    ui.legenda_variacao(ca)

    esq, dir_ = st.columns(2, gap="large")
    with esq:
        como_saem(a, b, va, vb)
    with dir_:
        saldo_no_tempo(a, b)
    panorama_salarios(a, b)
    ui.detalhes(todos[["grupo", "sexo", "raca", "admissoes", "desligamentos", "saldo", "salario_adm", "pct_pedido",
                       "pct_sem_justa"]].rename(columns={"grupo": "Grupo"}), "desigualdades_grupos")


def como_saem(a, b, va, vb):
    fig = go.Figure()
    indicadores = ["% a pedido", "% sem justa causa"]
    for nome, v, cor in ((a, va, ch.GRUPO_A), (b, vb, ch.GRUPO_B)):
        valores = [v["pct_pedido"], v["pct_sem_justa"]]
        fig.add_bar(x=indicadores, y=valores, name=nome, marker_color=cor, text=[ch.fmt_pct(x) for x in valores],
                    textposition="outside", cliponaxis=False,
                    hovertemplate=nome + " · %{x}: %{text}<extra></extra>")
    mais = "mais" if va["pct_pedido"] > vb["pct_pedido"] else "menos"
    ch.estilo(fig, f"{a} pedem para sair {mais} que {b.lower()}", yfmt=".0%", altura=380, legenda=True)
    fig.update_yaxes(showticklabels=False, showgrid=False, range=[0, max(va["pct_pedido"], vb["pct_pedido"],
                                                                     va["pct_sem_justa"], vb["pct_sem_justa"]) * 1.2])
    st.plotly_chart(fig, key="des_saida")
    st.caption("Parcela dos desligamentos de cada grupo que foi a pedido (voluntária) ou sem justa causa (demissão).")


def saldo_no_tempo(a, b):
    modo = st.segmented_control("Saldo", ["Saldo acumulado", "Saldo mensal"], default="Saldo acumulado", required=True,
                                key="des_modo", label_visibility="collapsed")
    fig = go.Figure()
    finais = []
    for nome, cor in ((a, ch.GRUPO_A), (b, ch.GRUPO_B)):
        sexo, raca = GRUPOS[nome]
        m = nivel(df, f, "mes", "sexo", "raca", sexo=sexo, raca=raca)
        y = m["saldo"].cumsum() if modo == "Saldo acumulado" else m["saldo"]  # soma corrida da série já agregada
        fig.add_scatter(x=m["mes"], y=y, mode="lines", line=dict(color=cor, width=2), name=nome,
                        customdata=list(zip(m["mes"].map(ch.fmt_periodo), y.map(lambda v: ch.fmt_int(v, True)))),
                        hovertemplate=nome + " · %{customdata[0]}: %{customdata[1]} vagas<extra></extra>")
        finais.append((nome, m["saldo"].sum()))
    titulo = f"Saldo no período: {finais[0][0]} {ch.fmt_abrev(finais[0][1], True)}; {finais[1][0].lower()} " \
             f"{ch.fmt_abrev(finais[1][1], True)}"
    ch.estilo(fig, titulo, yfmt=",.0f", altura=340, legenda=True)
    fig.update_xaxes(tickformat="%Y", dtick="M12", ticklabelmode="period")
    st.plotly_chart(fig, key="des_saldo")
    st.caption("Saldo = admissões − desligamentos. Os grupos têm tamanhos muito diferentes: compare o formato das "
               "curvas, não só a altura.")


def panorama_salarios(a, b):
    d = todos.assign(k_sexo=todos["sexo"].map(ch.chave), k_raca=todos["raca"].map(ch.chave))
    d["raca_rotulo"] = d["raca"].str.capitalize()
    fig = go.Figure()
    tabela = d.pivot(index="raca_rotulo", columns="k_sexo", values="salario_adm").sort_values("homem")
    for _, linha in tabela.iterrows():
        fig.add_scatter(x=[linha.get("mulher"), linha.get("homem")], y=[linha.name] * 2, mode="lines",
                        line=dict(color=ch.CINZA_CLARO, width=3), hoverinfo="skip", showlegend=False)
    for k_sexo, (rotulo, _) in SEXOS.items():
        s = d[d["k_sexo"] == k_sexo]
        fig.add_scatter(x=s["salario_adm"], y=s["raca_rotulo"], mode="markers", name=rotulo,
                        marker=dict(size=13, color=ch.cor(k_sexo)),
                        customdata=list(zip(s["grupo"], s["salario_adm"].map(ch.fmt_brl))),
                        hovertemplate="%{customdata[0]}: %{customdata[1]}<extra></extra>")
    for nome, cor, letra in ((a, ch.GRUPO_A, "A"), (b, ch.GRUPO_B, "B")):
        linha = d[d["grupo"] == nome].iloc[0]
        fig.add_scatter(x=[linha["salario_adm"]], y=[linha["raca_rotulo"]], mode="markers+text", text=[letra],
                        textposition="top center", textfont=dict(color=cor, size=13), showlegend=False,
                        hoverinfo="skip", marker=dict(size=22, color="rgba(0,0,0,0)", line=dict(color=cor, width=2.5)))
    mulher_menos = (tabela["mulher"] < tabela["homem"]).all()
    topo, base = d.loc[d["salario_adm"].idxmax()], d.loc[d["salario_adm"].idxmin()]
    titulo = (("Em todas as raças/cores, mulheres entram ganhando menos que homens. " if mulher_menos else "")
              + f"Maior salário: {topo['grupo'].lower()} ({ch.fmt_brl(topo['salario_adm'])}); menor: "
              f"{base['grupo'].lower()} ({ch.fmt_brl(base['salario_adm'])})")
    ch.estilo(fig, titulo, x="Salário médio de admissão (R$)", xfmt=",.0f", altura=330, legenda=True)
    fig.update_yaxes(showgrid=False, categoryorder="array", categoryarray=tabela.index.tolist())
    fig.update_xaxes(showgrid=True, gridcolor="#EEF0F3")
    st.plotly_chart(fig, key="des_panorama")
    st.caption("Salário médio de admissão dos 10 grupos de sexo × raça/cor declarada. Os anéis marcam os grupos A e B.")


secao()
