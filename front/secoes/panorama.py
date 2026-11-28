"""Panorama: quanto emprego formal foi criado de 2020 a 2025, e quando?"""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import charts as ch
from core import ui
from core.filters import atuais
from core.queries import ANO_MAX, ANO_MIN, cubo, nivel

f = atuais()
df = cubo(f, [("ano",), ("mes",)])  # a única consulta da seção
comp = ui.comparacao(df, f)
if comp["atual"] is None or pd.isna(comp["atual"]["admissoes"]):
    st.warning("Nenhum dado para os filtros escolhidos.")
    st.stop()
tot, anos, meses = comp["atual"], nivel(df, f, "ano"), nivel(df, f, "mes")
pior, melhor_mes = meses.loc[meses["saldo"].idxmin()], meses.loc[meses["saldo"].idxmax()]

verbo = "ganhou" if tot["saldo"] >= 0 else "perdeu"
if len(anos) > 1:
    melhor = anos.loc[anos["saldo"].idxmax()]
    manchete = (f"De {f['ano_ini']} a {f['ano_fim']}, o emprego formal {verbo} {ch.fmt_abrev(abs(tot['saldo']))} de vagas. "
                f"{int(melhor['ano'])} foi o melhor ano ({ch.fmt_abrev(melhor['saldo'], True)}); o pior mês foi "
                f"{ch.fmt_periodo(pior['mes'])} ({ch.fmt_abrev(pior['saldo'], True)}).")
else:
    manchete = (f"Em {f['ano_ini']}, o emprego formal {verbo} {ch.fmt_abrev(abs(tot['saldo']))} de vagas. Melhor mês: "
                f"{ch.fmt_periodo(melhor_mes['mes'])} ({ch.fmt_abrev(melhor_mes['saldo'], True)}); pior: "
                f"{ch.fmt_periodo(pior['mes'])} ({ch.fmt_abrev(pior['saldo'], True)}).")
ui.cabecalho("Quanto emprego formal com carteira foi criado de 2020 a 2025, e quando?", manchete)

c = st.columns(4)
ui.kpi(c[0], "Admissões", comp, "admissoes", ch.fmt_abrev)
ui.kpi(c[1], "Desligamentos", comp, "desligamentos", ch.fmt_abrev, cor="inverse")
ui.kpi(c[2], "Saldo de vagas", comp, "saldo", lambda v: ch.fmt_abrev(v, True), tipo="abs")
ui.kpi(c[3], "Salário médio de admissão", comp, "salario_adm", ch.fmt_brl,
       ajuda="Soma dos salários válidos de admissão ÷ nº de salários válidos, em valores nominais.")
ui.legenda_variacao(comp)

# Rótulos de mês em português no tooltip (o Plotly só sabe os nomes em inglês)
meses["rotulo"] = meses["mes"].map(ch.fmt_periodo)


@st.fragment
def serie_mensal():
    modo = st.segmented_control("Métrica", ["Saldo mensal", "Admissões e desligamentos", "Saldo acumulado"],
                                default="Saldo mensal", required=True, key="pan_modo", label_visibility="collapsed")
    fig = go.Figure()
    if modo == "Saldo mensal":
        fig.add_bar(x=meses["mes"], y=meses["saldo"], customdata=meses[["rotulo"]].assign(v=meses["saldo"].map(
            lambda v: ch.fmt_int(v, True))), hovertemplate="%{customdata[0]}: %{customdata[1]} vagas<extra></extra>",
            marker_color=[ch.POSITIVO if v >= 0 else ch.NEGATIVO for v in meses["saldo"]])
        titulo = (f"Melhor mês: {ch.fmt_periodo(melhor_mes['mes'])} ({ch.fmt_abrev(melhor_mes['saldo'], True)}); "
                  f"pior: {ch.fmt_periodo(pior['mes'])} ({ch.fmt_abrev(pior['saldo'], True)})")
        legenda = "Saldo = admissões − desligamentos no mês. Verde: o mês criou vagas; laranja: fechou vagas."
    elif modo == "Admissões e desligamentos":
        for campo, nome in (("admissoes", "Admissões"), ("desligamentos", "Desligamentos")):
            fig.add_scatter(x=meses["mes"], y=meses[campo], mode="lines", line=dict(color=ch.cor(campo), width=2),
                            name=nome, customdata=meses[["rotulo"]].assign(v=meses[campo].map(ch.fmt_int)),
                            hovertemplate=f"{nome} em %{{customdata[0]}}: %{{customdata[1]}}<extra></extra>")
            fig.add_annotation(x=meses["mes"].iloc[-1], y=meses[campo].iloc[-1], text=nome, showarrow=False,
                               xanchor="left", xshift=4, font=dict(color=ch.cor(campo), size=12))
        acima = int((meses["saldo"] > 0).sum())
        titulo = f"Admissões superaram os desligamentos em {acima} de {len(meses)} meses"
        legenda = "Movimentações com carteira assinada por mês, já com declarações fora do prazo e exclusões."
    else:
        acumulado = meses["saldo"].cumsum()  # soma corrida da série mensal já agregada no banco
        fig.add_scatter(x=meses["mes"], y=acumulado, mode="lines", fill="tozeroy", line_color=ch.POSITIVO,
                        customdata=meses[["rotulo"]].assign(v=acumulado.map(lambda v: ch.fmt_int(v, True))),
                        hovertemplate="Até %{customdata[0]}: %{customdata[1]} vagas<extra></extra>")
        titulo = f"Saldo acumulado chega a {ch.fmt_abrev(acumulado.iloc[-1], True)} vagas em {meses['rotulo'].iloc[-1]}"
        legenda = "Soma dos saldos mensais desde o início do período filtrado."
    ch.estilo(fig, titulo, yfmt=",.0f", altura=400)
    fig.update_xaxes(tickformat="%Y", dtick="M12", ticklabelmode="period")
    if f["ano_ini"] == ANO_MIN:
        ch.marcar_pandemia(fig)
    if f["ano_fim"] == ANO_MAX:
        ch.marcar_provisorio(fig, meses["mes"].max())
    st.plotly_chart(fig, key="pan_serie")
    st.caption(legenda)


esq, dir_ = st.columns([2, 1], gap="large")
with esq:
    serie_mensal()
with dir_:
    fig = go.Figure(go.Bar(x=anos["ano"].astype(str), y=anos["saldo"], text=anos["saldo"].map(lambda v: ch.fmt_abrev(v, True)),
                           textposition="outside", cliponaxis=False,
                           marker_color=[ch.POSITIVO if v >= 0 else ch.NEGATIVO for v in anos["saldo"]],
                           customdata=anos["saldo"].map(lambda v: ch.fmt_int(v, True)),
                           hovertemplate="%{x}: %{customdata} vagas<extra></extra>"))
    melhor_ano = anos.loc[anos["saldo"].idxmax()]
    ch.estilo(fig, f"{int(melhor_ano['ano'])} teve o maior saldo anual", yfmt=",.0f", altura=400)
    fig.update_yaxes(showticklabels=False, showgrid=False)
    st.plotly_chart(fig, key="pan_anos")
    st.caption(f"Saldo de cada ano.{' 2025 ainda tem meses provisórios.' if f['ano_fim'] == ANO_MAX else ''}")

ui.detalhes(meses.drop(columns="rotulo")[["mes", "admissoes", "desligamentos", "saldo", "salario_adm", "pct_pedido",
                                          "pct_sem_justa"]], "panorama_mensal")
