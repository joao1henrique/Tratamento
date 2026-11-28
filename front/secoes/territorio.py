"""Território e Idade: como emprego, salário e rotatividade mudam por estado, região e faixa etária?"""
import json
from pathlib import Path

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from core import charts as ch
from core import ui
from core.filters import atuais
from core.queries import NI_DESCRICAO, cubo, em_paralelo, nivel

PERGUNTA = "Como emprego, salário e rotatividade mudam por estado, região e faixa etária?"
GEOJSON = Path(__file__).resolve().parents[1] / "assets" / "br_uf.geojson"
METRICAS = ["Saldo de vagas", "Salário médio de admissão", "% a pedido", "Desligamentos por admissão"]
ESCALAS = {"saldo": ("RdBu", 0), "salario_adm": ("Blues", None), "pct_pedido": ("Oranges", None),
           "razao_desl_adm": ("Reds", None)}
JOVENS = "18 a 24"


@st.cache_data
def malha():
    """GeoJSON das UFs salvo em front/assets (None se o arquivo não existir)."""
    return json.loads(GEOJSON.read_text(encoding="utf-8")) if GEOJSON.exists() else None


f = atuais()
# Duas consultas, uma por tabela fato, rodando ao mesmo tempo: UF e saídas vêm de fato_movimentacao; idade, de fato_perfil
mov, perfil = em_paralelo(
    lambda: cubo(f, [("uf",), ("ano",), ("ano", "uf")]),
    lambda: cubo(f, [("ano",), ("faixa",), ("ano", "faixa"), ("uf",), ("ano", "uf"), ("uf", "faixa"),
                     ("ano", "uf", "faixa")], fato="perfil"))
ufs = nivel(mov, f, "uf")
ufs = ufs[ufs["uf"] != "NI"]  # UF não identificada não tem geometria
if ufs.empty:
    st.warning("Nenhum dado para os filtros escolhidos.")
    st.stop()


def participacao_jovens(foco):
    """% das admissões feitas por pessoas de 18 a 24 anos (atual e variação), a partir de linhas já somadas no banco."""
    filtro = {"uf": foco} if foco else {}
    dims = ("uf",) if foco else ()
    jovem = ui.comparacao(perfil, f, *dims, "faixa", faixa=JOVENS, **filtro)
    todos = ui.comparacao(perfil, f, *dims, **filtro)
    if jovem["atual"] is None:
        return float("nan"), None, None
    atual = jovem["atual"]["admissoes"] / todos["atual"]["admissoes"]
    delta = None
    if jovem["base"] is not None and todos["base"] is not None:
        antes = jovem["base"]["admissoes"] / todos["base"]["admissoes"]
        agora = jovem["ref"]["admissoes"] / todos["ref"]["admissoes"]
        delta = f"{ch.fmt_dec((agora - antes) * 100, 1, True)} p.p. {jovem['rotulo']}"
    anual = (jovem["anual"]["admissoes"] / todos["anual"]["admissoes"]).tolist() if len(jovem["anual"]) > 1 else None
    return atual, delta, anual


def mapa(foco, metrica):
    coluna, texto, formato = ch.INDICADORES[metrica]
    escala, meio = ESCALAS[coluna]
    d = ufs.dropna(subset=[coluna])
    custom = [d["uf"], d[coluna].map(texto)]
    geo = malha()
    if geo:
        fig = px.choropleth(d, geojson=geo, locations="uf", featureidkey="properties.sigla", color=coluna,
                            color_continuous_scale=escala, color_continuous_midpoint=meio, custom_data=custom)
        fig.update_geos(fitbounds="locations", visible=False)
        fig.update_traces(marker_line_color=["#111" if u == foco else "white" for u in d["uf"]],
                          marker_line_width=[3 if u == foco else 0.6 for u in d["uf"]])
        fig.update_coloraxes(colorbar=dict(tickformat=formato, title_text="", thickness=12, len=0.7))
        campo = "location"
    else:  # sem o GeoJSON, barras no lugar do mapa
        d = d.sort_values(coluna)
        fig = px.bar(d, x=coluna, y="uf", orientation="h", custom_data=custom)
        fig.update_traces(marker_color=[ch.DESTAQUE if (u == foco or not foco) else ch.CINZA_CLARO for u in d["uf"]])
        campo = "y"
    fig.update_traces(hovertemplate="%{customdata[0]}: %{customdata[1]}<extra></extra>")
    topo, base = d.loc[d[coluna].idxmax()], d.loc[d[coluna].idxmin()]
    ch.estilo(fig, f"{metrica}: maior em {topo['uf']} ({texto(topo[coluna])}), menor em {base['uf']} "
                   f"({texto(base[coluna])})", altura=520)
    fig.update_layout(dragmode=False, margin=dict(t=50, l=0, r=0, b=0))
    chave = f"ter_mapa_{foco}_{metrica}"
    st.plotly_chart(fig, key=chave, on_select=ui.ao_clicar(chave, "uf_foco", campo), selection_mode="points")
    st.caption("Clique num estado para ver só ele nos números e no gráfico de idade. "
               + ("Saldo em azul = criou vagas; vermelho = fechou." if coluna == "saldo" else ""))


def idades(foco):
    metrica = st.segmented_control("Métrica por idade", ["Saldo de vagas", "Salário médio de admissão"],
                                   default="Saldo de vagas", required=True, key="ter_idade_metrica",
                                   label_visibility="collapsed")
    coluna, texto, formato = ch.INDICADORES[metrica]
    d = nivel(perfil, f, "uf", "faixa", uf=foco) if foco else nivel(perfil, f, "faixa")
    d = d[d["faixa"] != NI_DESCRICAO].dropna(subset=[coluna])
    cores = [ch.NEGATIVO if (coluna == "saldo" and v < 0) else ch.DESTAQUE for v in d[coluna]]
    fig = go.Figure(go.Bar(x=d["faixa"], y=d[coluna], marker_color=cores, text=d[coluna].map(texto),
                           textposition="outside", cliponaxis=False,
                           hovertemplate="%{x} anos: %{text}<extra></extra>"))
    onde = foco or "Brasil"
    if coluna == "saldo":
        topo = d.loc[d[coluna].idxmax()]
        negativas = d[d[coluna] < 0]["faixa"].tolist()
        titulo = (f"{onde}: {topo['faixa']} anos é a faixa com maior saldo"
                  + (f"; a partir de {negativas[0]} anos o saldo é negativo" if negativas else ""))
    else:
        topo = d.loc[d[coluna].idxmax()]
        titulo = (f"{onde}: o salário de admissão vai de {texto(d[coluna].iloc[0])} ({d['faixa'].iloc[0]}) a "
                  f"{texto(topo[coluna])} ({topo['faixa']} anos)")
    ch.estilo(fig, titulo, x="Faixa etária (anos)", yfmt=formato, altura=470)
    fig.update_yaxes(showticklabels=False, showgrid=False)
    st.plotly_chart(fig, key="ter_idade")
    st.caption("Faixa etária vem da tabela fato_perfil, que não tem setor nem motivo de saída.")


@st.fragment
def secao():
    foco = st.session_state.get("uf_foco")
    if foco not in set(ufs["uf"]):
        foco = st.session_state["uf_foco"] = None
    metrica = st.session_state.get("ter_metrica") or METRICAS[0]
    coluna, texto, _ = ch.INDICADORES[metrica]
    comp = ui.comparacao(mov, f, "uf", uf=foco) if foco else ui.comparacao(mov, f)
    jovens, jovens_delta, jovens_anual = participacao_jovens(foco)

    ordem = ufs.dropna(subset=[coluna]).sort_values(coluna, ascending=False).reset_index(drop=True)
    if foco:
        pos = int(ordem.index[ordem["uf"] == foco][0]) + 1
        manchete = (f"{foco} ficou em {pos}º de {len(ordem)} estados em {metrica.lower()} "
                    f"({texto(ordem.loc[pos - 1, coluna])}); jovens de 18 a 24 anos foram {ch.fmt_pct(jovens)} "
                    "das admissões no estado.")
    else:
        manchete = (f"{ordem['uf'].iloc[0]} lidera em {metrica.lower()} ({texto(ordem[coluna].iloc[0])}) e "
                    f"{ordem['uf'].iloc[-1]} fica por último ({texto(ordem[coluna].iloc[-1])}); jovens de 18 a 24 "
                    f"anos foram {ch.fmt_pct(jovens)} das admissões.")
    ui.cabecalho(PERGUNTA, manchete)

    c = st.columns(4)
    ui.kpi(c[0], "Saldo de vagas", comp, "saldo", lambda v: ch.fmt_abrev(v, True), tipo="abs")
    ui.kpi(c[1], "Salário médio de admissão", comp, "salario_adm", ch.fmt_brl)
    ui.kpi(c[2], "% a pedido", comp, "pct_pedido", ch.fmt_pct, tipo="pp", cor="off",
           ajuda="Desligamentos pedidos pelo trabalhador ÷ total de desligamentos.")
    c[3].metric("Jovens (18–24) nas admissões", ch.fmt_pct(jovens), jovens_delta, delta_color="off", border=True,
                chart_data=jovens_anual, help="Admissões de pessoas de 18 a 24 anos ÷ total de admissões.")
    ui.legenda_variacao(comp)

    s1, s2, s3 = st.columns([3, 1.4, 1.6], vertical_alignment="bottom")
    with s1:
        st.segmented_control("Métrica do mapa", METRICAS, default=METRICAS[0], required=True, key="ter_metrica")
    with s2:
        ui.foco("Estado em foco", sorted(ufs["uf"]), "uf_foco", "Todos (Brasil)",
                ajuda="Também dá para clicar no mapa.")
    s3.caption(f"Mostrando **{foco}**. Para desfazer, escolha “Todos (Brasil)”." if foco else
               "Clique num estado no mapa para ver só ele nos números e no gráfico de idade.")

    esq, dir_ = st.columns([3, 2], gap="large")
    with esq:
        mapa(foco, metrica)
    with dir_:
        idades(foco)
    ui.detalhes(ufs, "territorio_ufs")


secao()
