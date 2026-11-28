"""Consultas SQL parametrizadas (somente SELECT). Toda agregação acontece no banco.

Padrão: UMA consulta por seção (`cubo`). Um CTE agrega a tabela fato uma única vez no grão mais fino pedido
(só códigos, sem JOIN) e um GROUPING SETS soma esse resultado pequeno em vários níveis de uma vez
(ex.: total, por ano, por setor, por ano × setor). Os gráficos da seção só selecionam linhas desse resultado.
Agregar a fato direto com GROUPING SETS levava 7–19 s; assim leva 1–2 s.

Colunas reais (Tratamento/sql/criar_tabelas.sql):
  fato_movimentacao: competencia, uf, setor, sexo, raca_cor, tipo_movimentacao, qtd_admissoes,
                     qtd_desligamentos, saldo, qtd_salario_valido, soma_salario, soma_horas
  fato_perfil:       competencia, uf, sexo, raca_cor, faixa_etaria, grupo, + as mesmas medidas
  dim_uf: codigo, sigla, nome, regiao | dim_setor, dim_sexo, dim_raca_cor, dim_faixa_etaria: codigo, descricao
  dim_tipo_movimentacao: codigo, descricao, grupo, subgrupo
"""
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pandas as pd
from streamlit.runtime.scriptrunner import add_script_run_ctx, get_script_run_ctx

from core.db import consulta

ANO_MIN, ANO_MAX = 2020, 2025
MOTIVOS = ["a pedido", "sem justa causa", "término de contrato", "justa causa", "outros"]
NI_DESCRICAO = "Não identificado"

FATO = {"mov": "fato_movimentacao", "perfil": "fato_perfil"}
# dimensão -> (expressão no CTE, sobre a fato; expressão de saída; JOIN de saída)
DIM = {
    "cmp": ("CASE WHEN f.competencia >= :d_atual THEN 'atual' ELSE 'anterior' END", "b.cmp", ""),
    "ano": ("EXTRACT(YEAR FROM f.competencia)::int", "b.ano", ""),
    "mes": ("f.competencia", "b.mes", ""),
    "setor": ("f.setor", "s.descricao", "JOIN dim_setor s ON s.codigo = b.setor"),
    "uf": ("f.uf", "u.sigla", "JOIN dim_uf u ON u.codigo = b.uf"),
    "sexo": ("f.sexo", "sx.descricao", "JOIN dim_sexo sx ON sx.codigo = b.sexo"),
    "raca": ("f.raca_cor", "r.descricao", "JOIN dim_raca_cor r ON r.codigo = b.raca"),
    "faixa": ("f.faixa_etaria", "fe.descricao", "JOIN dim_faixa_etaria fe ON fe.codigo = b.faixa"),
    "motivo": (None, "t.subgrupo", ""),  # vem do tipo de movimentação, que o CTE de fato_movimentacao sempre traz
}
TEMPO = {"ano", "mes"}


def periodo_anterior(f):
    """(ano_ini, ano_fim) do período imediatamente anterior, de mesmo tamanho; None se sair de 2020."""
    anos = f["ano_fim"] - f["ano_ini"] + 1
    return None if f["ano_ini"] - anos < ANO_MIN else (f["ano_ini"] - anos, f["ano_ini"] - 1)


def _conjuntos(conjuntos):
    """Todo conjunto sem ano/mês ganha 'cmp' (atual × anterior), e o total geral ('cmp',) sempre existe."""
    saida = [("cmp",)]
    for c in conjuntos:
        c = tuple(c) if TEMPO & set(c) else ("cmp",) + tuple(c)
        if c not in saida:
            saida.append(c)
    return saida


def _rotulo(dims):
    return "|".join(sorted(dims))


def _medidas(fato):
    """Somas e indicadores; médias sempre como razão de somas, protegidas com NULLIF."""
    adm = "t.grupo = 'Admissão'" if fato == "mov" else "b.grupo = 'Admissão'"
    sql = f"""SUM(b.adm) AS admissoes, SUM(b.desl) AS desligamentos, SUM(b.saldo) AS saldo,
        (SUM(b.soma_sal) FILTER (WHERE {adm}) / NULLIF(SUM(b.n_sal) FILTER (WHERE {adm}), 0))::float8 AS salario_adm,
        SUM(b.desl)::float8 / NULLIF(SUM(b.adm), 0) AS razao_desl_adm"""
    if fato == "mov":
        for nome, subgrupo in [("pct_pedido", "a pedido"), ("pct_sem_justa", "sem justa causa")]:
            sql += (f",\n        SUM(b.desl) FILTER (WHERE t.subgrupo = '{subgrupo}')::float8"
                    f" / NULLIF(SUM(b.desl), 0) AS {nome}")
    return sql


def _where(f, ignorar):
    """Filtros da barra do topo como condições com parâmetros (nunca texto concatenado)."""
    condicoes = []
    params = {}
    if f["regioes"] and "regioes" not in ignorar:
        condicoes.append("f.uf IN (SELECT codigo FROM dim_uf WHERE regiao IN :regioes)")
        params["regioes"] = tuple(f["regioes"])
    for filtro, coluna in (("sexos", "f.sexo"), ("racas", "f.raca_cor")):
        if f[filtro] and filtro not in ignorar:
            condicoes.append(f"{coluna} IN :{filtro}")
            params[filtro] = tuple(f[filtro])
    return condicoes, params


def cubo(f, conjuntos, fato="mov", ignorar=()):
    """Uma consulta por seção: indicadores somados em vários níveis (GROUPING SETS) com os filtros aplicados.

    conjuntos: tuplas de dimensões de DIM, ex. [("ano",), ("setor",), ("ano", "setor")]. Sempre inclui o período
    anterior de mesmo tamanho (coluna cmp) para as variações dos KPIs. Use `nivel` para ler um conjunto.
    ignorar: filtros da barra que não valem na seção (ex.: "sexos" quando a seção compara os sexos).
    """
    conj = _conjuntos(conjuntos)
    dims = list(dict.fromkeys(d for c in conj for d in c))
    internas = [d for d in dims if DIM[d][0]]
    extra = ["f.tipo_movimentacao AS tipo"] if fato == "mov" else ["f.grupo AS grupo"]

    ant = periodo_anterior(f)
    condicoes, params = _where(f, ignorar)
    condicoes.insert(0, "f.competencia BETWEEN :d_ini AND :d_fim")
    params.update(d_ini=date(ant[0] if ant else f["ano_ini"], 1, 1), d_fim=date(f["ano_fim"], 12, 1),
                  d_atual=date(f["ano_ini"], 1, 1))

    selecao_cte = [f"{DIM[d][0]} AS {d}" for d in internas] + extra
    joins = [DIM[d][2] for d in dims if DIM[d][2]]
    if fato == "mov":
        joins.insert(0, "JOIN dim_tipo_movimentacao t ON t.codigo = b.tipo")
    saida = {d: DIM[d][1] for d in dims}
    sets = ", ".join("(" + ", ".join(saida[d] for d in c) + ")" for c in conj)
    sql = f"""WITH b AS (
    SELECT {', '.join(selecao_cte)},
        SUM(f.qtd_admissoes) AS adm, SUM(f.qtd_desligamentos) AS desl, SUM(f.saldo) AS saldo,
        SUM(f.qtd_salario_valido) AS n_sal, SUM(f.soma_salario) AS soma_sal
    FROM {FATO[fato]} f WHERE {' AND '.join(condicoes)}
    GROUP BY {', '.join(str(i + 1) for i in range(len(selecao_cte)))})
SELECT {', '.join(f'{saida[d]} AS {d}' for d in dims)}, GROUPING({', '.join(saida.values())}) AS _g,
    {_medidas(fato)}
FROM b {' '.join(joins)}
GROUP BY GROUPING SETS ({sets})"""
    df = consulta(sql, params)
    # GROUPING(): bit 1 = dimensão somada (fora do conjunto); o bit mais à esquerda é a primeira dimensão
    mascaras = {sum(1 << (len(dims) - 1 - i) for i, d in enumerate(dims) if d not in c): _rotulo(c) for c in conj}
    df["_nivel"] = df.pop("_g").map(mascaras)
    if "mes" in df:
        df["mes"] = pd.to_datetime(df["mes"])
    return df


def em_paralelo(*chamadas):
    """Roda consultas independentes ao mesmo tempo (ex.: uma em cada tabela fato): espera a mais lenta, não a soma."""
    contexto = get_script_run_ctx()

    def rodar(chamada):
        add_script_run_ctx(threading.current_thread(), contexto)  # cache, spinner e st.error funcionam na thread
        return chamada()

    with ThreadPoolExecutor(len(chamadas)) as executor:
        return [futuro.result() for futuro in [executor.submit(rodar, c) for c in chamadas]]


def nivel(df, f, *dims, cmp="atual", **igual):
    """Linhas de um conjunto do cubo, no período atual (ou cmp='anterior'). `igual` filtra valores: setor='X'."""
    tem_tempo = bool(TEMPO & set(dims))
    chave = _rotulo(dims if tem_tempo else ("cmp",) + dims)
    d = df[df["_nivel"] == chave]
    if tem_tempo:
        ano = d["ano"] if "ano" in dims else d["mes"].dt.year
        d = d[ano.between(f["ano_ini"], f["ano_fim"])]
    else:
        d = d[d["cmp"] == cmp]
    for coluna, valor in igual.items():
        d = d[d[coluna] == valor]
    d = d.drop(columns=[c for c in DIM if c not in dims and c in d] + ["_nivel"])
    if "ano" in dims:
        d = d.astype({"ano": int})
    return d.sort_values(list(dims)).reset_index(drop=True) if dims else d.reset_index(drop=True)


def totais_gerais():
    """Totais sem filtro das duas tabelas fato, para o card de validação."""
    medidas = "SUM(qtd_admissoes) AS admissoes, SUM(qtd_desligamentos) AS desligamentos, SUM(saldo) AS saldo"
    return consulta(f"SELECT 'fato_movimentacao' AS tabela, {medidas} FROM fato_movimentacao "
                    f"UNION ALL SELECT 'fato_perfil', {medidas} FROM fato_perfil")
