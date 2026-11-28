"""Rotatividade: em que setores as pessoas mais saem, e por quê (a pedido ou demitidas)?"""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from core import charts as ch
from core import ui
from core.filters import atuais
from core.queries import MOTIVOS, NI_DESCRICAO, cubo, nivel

PERGUNTA = "Em que setores as pessoas mais saem do emprego, e por quê: pediram para sair ou foram demitidas?"
METRICAS = ["% a pedido", "% sem justa causa", "Desligamentos por admissão"]

f = atuais()
# A única consulta da seção: clicar num setor ou trocar a métrica só seleciona linhas deste resultado
df = cubo(f, [("setor",), ("ano",), ("ano", "setor"), ("ano", "motivo"), ("ano", "setor", "motivo")])
total = nivel(df, f)
if total.empty or pd.isna(total["admissoes"].iloc[0]):
    st.warning("Nenhum dado para os filtros escolhidos.")
    st.stop()
setores = nivel(df, f, "setor")
# Fora do ranking: "Não identificado" e setores com menos de 0,1% das admissões (ex.: organismos internacionais)
setores = setores[(setores["setor"] != NI_DESCRICAO) & (setores["admissoes"] >= 0.001 * total["admissoes"].iloc[0])]
setores["nome"] = setores["setor"].map(ch.curto)
por_nome = dict(zip(setores["nome"], setores["setor"]))


def manchete(foco, anual):
    onde = f"Em {ch.curto(foco)}" if foco else "No conjunto dos setores"
    ult = anual.iloc[-1]
    texto = f"{onde}, {ch.fmt_pct(ult['pct_pedido'])} dos desligamentos foram a pedido em {int(ult['ano'])}"
    if len(anual) > 1:
        pico = anual.loc[anual["pct_pedido"].idxmax()]
        if int(pico["ano"]) == int(ult["ano"]):
            texto += ", o maior nível da série"
        elif anual["pct_pedido"].min() == ult["pct_pedido"]:
            texto += ", o menor nível da série"
        else:
            texto += f", abaixo do pico de {ch.fmt_pct(pico['pct_pedido'])} em {int(pico['ano'])}"
    if not foco:
        top = setores.loc[setores["pct_pedido"].idxmax()]
        texto += f". Quem mais pede para sair: {top['nome']} ({ch.fmt_pct(top['pct_pedido'])})"
    return texto + "."


def ranking(foco):
    metrica = st.segmented_control("Métrica do ranking", METRICAS, default=METRICAS[0], required=True, key="rot_metrica")
    coluna, texto, formato = ch.INDICADORES[metrica]
    d = setores.dropna(subset=[coluna]).sort_values(coluna)
    cores = [ch.DESTAQUE if (s == foco or not foco) else ch.CINZA_CLARO for s in d["setor"]]
    fig = go.Figure(go.Bar(x=d[coluna], y=d["nome"], orientation="h", marker_color=cores,
                           text=d[coluna].map(texto), textposition="outside", cliponaxis=False,
                           customdata=d[["setor"]].assign(v=d[coluna].map(texto)),
                           hovertemplate="%{customdata[0]}<br>" + metrica + ": %{customdata[1]}<extra></extra>"))
    top = d.iloc[-1]
    ch.estilo(fig, f"{top['nome']} lidera em {metrica.lower()} ({texto(top[coluna])})", xfmt=formato,
              altura=24 * len(d) + 90)
    fig.update_xaxes(showticklabels=False, range=[0, d[coluna].max() * 1.15])  # espaço para o rótulo da maior barra
    fig.update_yaxes(showgrid=False)
    if coluna == "razao_desl_adm":
        fig.add_vline(x=1, line_dash="dot", line_color="#666")
    chave = f"rot_rank_{foco}"  # chave nova a cada foco: a seleção antiga do gráfico some junto
    st.plotly_chart(fig, key=chave, on_select=ui.ao_clicar(chave, "setor_foco", "y", por_nome), selection_mode="points")
    st.caption({"% a pedido": "Desligamentos pedidos pelo trabalhador ÷ total de desligamentos (saída voluntária).",
                "% sem justa causa": "Demissões sem justa causa ÷ total de desligamentos (saída involuntária).",
                "Desligamentos por admissão": "Desligamentos ÷ admissões. Acima de 1 (linha pontilhada), "
                                              "o setor fechou mais vagas do que abriu."}[metrica])


def motivos(foco, anual):
    mot = nivel(df, f, "ano", "setor", "motivo", setor=foco) if foco else nivel(df, f, "ano", "motivo")
    mot = mot[mot["motivo"].isin(MOTIVOS)].merge(anual[["ano", "desligamentos"]], on="ano", suffixes=("", "_ano"))
    mot["pct"] = mot["desligamentos"] / mot["desligamentos_ano"]
    fig = px.bar(mot, x="pct", y=mot["ano"].astype(str), color="motivo", orientation="h",
                 category_orders={"motivo": MOTIVOS}, color_discrete_map={m: ch.cor(m) for m in MOTIVOS},
                 custom_data=[mot["motivo"], mot["pct"].map(ch.fmt_pct), mot["desligamentos"].map(ch.fmt_int)])
    fig.update_traces(hovertemplate="%{y} · %{customdata[0]}: %{customdata[1]} (%{customdata[2]} saídas)<extra></extra>")
    pedido = mot[mot["motivo"] == "a pedido"].set_index("ano")["pct"]
    titulo = (f"Saídas a pedido: de {ch.fmt_pct(pedido.iloc[0])} em {pedido.index[0]} para "
              f"{ch.fmt_pct(pedido.iloc[-1])} em {pedido.index[-1]}") if len(pedido) > 1 else "Motivos das saídas"
    ch.estilo(fig, titulo, xfmt=".0%", altura=24 * len(setores) + 90, legenda=True)
    fig.update_yaxes(autorange="reversed", showgrid=False)
    st.plotly_chart(fig, key="rot_motivos")
    st.caption(f"Motivos dos desligamentos a cada ano · {ch.curto(foco) if foco else 'todos os setores'}.")


def dispersao(foco):
    d = nivel(df, f, "ano", "setor")
    d = d[d["setor"].isin(setores["setor"])].dropna(subset=["salario_adm", "pct_pedido"]).copy()
    d["nome"] = d["setor"].map(ch.curto)
    d["grupo"] = ["Em foco" if s == foco else "Setor" for s in d["setor"]]
    d["rotulo"] = [n if (s == foco or not foco) else "" for n, s in zip(d["nome"], d["setor"])]
    ult = d[d["ano"] == d["ano"].max()]
    r = ult["salario_adm"].corr(ult["pct_pedido"]) if len(ult) > 2 else float("nan")
    if r <= -0.3:
        titulo = "Setores que pagam menos na admissão perdem mais gente por vontade própria"
    elif r >= 0.3:
        titulo = "Setores que pagam mais na admissão têm mais pedidos de demissão"
    else:
        titulo = "O salário de admissão explica pouco os pedidos de demissão"
    fig = px.scatter(d, x="salario_adm", y="pct_pedido", size="admissoes", size_max=45, animation_frame="ano",
                     animation_group="setor", color="grupo", text="rotulo",
                     color_discrete_map={"Em foco": ch.DESTAQUE, "Setor": ch.DESTAQUE if not foco else ch.CINZA_CLARO},
                     range_x=[d["salario_adm"].min() * 0.9, d["salario_adm"].max() * 1.05],
                     range_y=[0, d["pct_pedido"].max() * 1.1],
                     custom_data=[d["setor"], d["salario_adm"].map(ch.fmt_brl), d["pct_pedido"].map(ch.fmt_pct),
                                  d["admissoes"].map(ch.fmt_abrev)])
    modelo = ("%{customdata[0]}<br>Salário de admissão: %{customdata[1]}<br>A pedido: %{customdata[2]}"
              "<br>Admissões: %{customdata[3]}<extra></extra>")
    for traco in [*fig.data, *(t for quadro in fig.frames for t in quadro.data)]:
        traco.hovertemplate = modelo
        traco.textposition = "top center"
        traco.textfont = dict(size=10, color="#555")
    ch.estilo(fig, f"{titulo} (r = {ch.fmt_dec(r)} em {ult['ano'].iloc[0]})", x="Salário médio de admissão (R$)",
              y="% dos desligamentos a pedido", xfmt=",.0f", yfmt=".0%", altura=480)
    if fig.layout.sliders:  # com um único ano não há animação
        fig.layout.sliders[0].currentvalue.prefix = "Ano: "
        fig.layout.sliders[0].active = len(fig.frames) - 1
    fig.update_layout(margin=dict(b=40))
    st.plotly_chart(fig, key="rot_animado")
    st.caption("Aperte ▶ para ver 2020 → 2025. Cada bolha é um setor; o tamanho é o volume de admissões. "
               "r = correlação entre setores no último ano: indica associação, não causa.")


@st.fragment
def secao():
    foco = st.session_state.get("setor_foco")
    if foco not in set(setores["setor"]):
        foco = st.session_state["setor_foco"] = None
    comp = ui.comparacao(df, f, "setor", setor=foco) if foco else ui.comparacao(df, f)
    ui.cabecalho(PERGUNTA, manchete(foco, comp["anual"]))

    c = st.columns(4)
    ui.kpi(c[0], "Desligamentos", comp, "desligamentos", ch.fmt_abrev, cor="inverse")
    ui.kpi(c[1], "% a pedido", comp, "pct_pedido", ch.fmt_pct, tipo="pp", cor="off",
           ajuda="Desligamentos pedidos pelo trabalhador ÷ total de desligamentos.")
    ui.kpi(c[2], "% sem justa causa", comp, "pct_sem_justa", ch.fmt_pct, tipo="pp", cor="inverse",
           ajuda="Demissões sem justa causa ÷ total de desligamentos.")
    ui.kpi(c[3], "Desligamentos por admissão", comp, "razao_desl_adm", ch.fmt_dec, cor="inverse",
           ajuda="Acima de 1, fecharam-se mais vagas do que se abriram.")
    ui.legenda_variacao(comp)

    sel, info = st.columns([2, 3], vertical_alignment="bottom")
    with sel:
        ui.foco("Setor em foco", sorted(setores["setor"]), "setor_foco", "Todos os setores",
                ajuda="Também dá para clicar numa barra do ranking.")
    info.caption(f"Mostrando **{ch.curto(foco)}**. Para desfazer, escolha “Todos os setores”." if foco else
                 "Clique numa barra do ranking para ver só aquele setor nos números e gráficos desta seção.")

    esq, dir_ = st.columns(2, gap="large")
    with esq:
        ranking(foco)
    with dir_:
        motivos(foco, comp["anual"])
    dispersao(foco)
    ui.detalhes(setores.drop(columns=["nome"]), "rotatividade_setores")


secao()
