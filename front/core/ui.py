"""Blocos fixos de toda seção: pergunta + manchete, KPIs com variação, foco por clique e detalhes (tabela + CSV)."""
import pandas as pd
import streamlit as st

from core import charts as ch
from core.queries import nivel, periodo_anterior

ROTULOS = {"ano": "Ano", "mes": "Mês", "setor": "Setor", "uf": "UF", "sexo": "Sexo", "raca": "Raça/cor",
           "faixa": "Faixa etária", "motivo": "Motivo", "admissoes": "Admissões", "desligamentos": "Desligamentos",
           "saldo": "Saldo", "salario_adm": "Salário médio de admissão", "razao_desl_adm": "Desligamentos por admissão",
           "pct_pedido": "% a pedido", "pct_sem_justa": "% sem justa causa"}
FORMATOS = {"mes": ch.fmt_periodo, "admissoes": ch.fmt_int, "desligamentos": ch.fmt_int,
            "saldo": lambda v: ch.fmt_int(v, True), "salario_adm": ch.fmt_brl, "razao_desl_adm": ch.fmt_dec,
            "pct_pedido": ch.fmt_pct, "pct_sem_justa": ch.fmt_pct}


def cabecalho(pergunta, manchete):
    """Pergunta da seção em letra pequena e a frase-manchete (gerada dos dados) logo abaixo."""
    st.caption(pergunta)
    st.markdown(f"### {manchete}")


def comparacao(df, f, *dims, **igual):
    """Valores do período atual e a base da variação, para os KPIs.

    Compara com o período anterior de mesmo tamanho; se ele cair antes de 2020 (ex.: 2020–2025 inteiro),
    compara o último ano do período com o ano anterior. `anual` alimenta a minilinha (sparkline) dos KPIs.
    """
    atual = nivel(df, f, *dims, **igual)
    anual = nivel(df, f, "ano", *dims, **igual)
    comp = {"atual": atual.iloc[0] if len(atual) else None, "anual": anual, "ref": None, "base": None, "rotulo": ""}
    ant = periodo_anterior(f)
    if ant and comp["atual"] is not None:
        base = nivel(df, f, *dims, cmp="anterior", **igual)
        if len(base):
            comp.update(ref=comp["atual"], base=base.iloc[0],
                        rotulo=f"vs {ant[0]}" if ant[0] == ant[1] else f"vs {ant[0]}–{ant[1]}")
    elif len(anual) >= 2:
        comp.update(ref=anual.iloc[-1], base=anual.iloc[-2], rotulo=f"{anual['ano'].iloc[-1]} × {anual['ano'].iloc[-2]}")
    return comp


def _delta(comp, campo, tipo):
    ref, base = comp["ref"], comp["base"]
    if ref is None or base is None or pd.isna(ref[campo]) or pd.isna(base[campo]):
        return None
    if tipo == "pp":
        texto = ch.fmt_dec((ref[campo] - base[campo]) * 100, 1, sinal=True) + " p.p."
    elif tipo == "abs":
        texto = ch.fmt_abrev(ref[campo] - base[campo], sinal=True)
    else:
        if base[campo] == 0:
            return None
        texto = ch.fmt_pct(ref[campo] / base[campo] - 1, sinal=True)
    return f"{texto} {comp['rotulo']}"


def kpi(coluna, rotulo, comp, campo, fmt, tipo="pct", cor="normal", ajuda=None):
    """st.metric com valor do período, variação e minilinha anual."""
    valor = comp["atual"][campo] if comp["atual"] is not None else float("nan")
    serie = comp["anual"][campo].tolist() if len(comp["anual"]) > 1 else None
    coluna.metric(rotulo, fmt(valor), _delta(comp, campo, tipo), delta_color=cor, help=ajuda, border=True,
                  chart_data=serie, chart_type="bar" if campo == "saldo" else "line")


def legenda_variacao(comp):
    if comp["rotulo"]:
        st.caption(f"Variação: {comp['rotulo'].replace('vs ', 'contra ')} (período anterior de mesmo tamanho ou, "
                   "no período completo, último ano contra o anterior). A minilinha mostra a evolução ano a ano.")


def foco(rotulo, opcoes, chave, todos, ajuda=None):
    """Caixa de seleção do item em foco (setor, UF), sincronizada com o clique no gráfico."""
    if st.session_state.get(chave) not in opcoes:
        st.session_state[chave] = None
    return st.selectbox(rotulo, [None] + list(opcoes), key=chave, help=ajuda, placeholder=todos,
                        format_func=lambda v: todos if v is None else v)


def ao_clicar(chave_grafico, chave_foco, campo, traduzir=None):
    """Callback de st.plotly_chart(on_select=...): o item clicado vira o foco da seção."""
    def callback():
        pontos = st.session_state[chave_grafico].selection.points
        if pontos:
            valor = pontos[0].get(campo)
            st.session_state[chave_foco] = (traduzir or {}).get(valor, valor)
    return callback


def detalhes(dados, nome):
    """Tabela formatada e download dos dados do gráfico, num expander fechado."""
    with st.expander("Detalhes: tabela e download (CSV)"):
        tela = dados.copy()
        for coluna, fmt in FORMATOS.items():
            if coluna in tela:
                tela[coluna] = tela[coluna].map(fmt)
        st.dataframe(tela.rename(columns=ROTULOS), hide_index=True, width="stretch")
        st.download_button("Baixar CSV", dados.rename(columns=ROTULOS).to_csv(index=False, sep=";", decimal=",")
                           .encode("utf-8-sig"), file_name=f"{nome}.csv", mime="text/csv", key=f"csv_{nome}")
