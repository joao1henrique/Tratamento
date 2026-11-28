"""Paleta única, formatação brasileira e estilo padrão dos gráficos (Plotly)."""
import unicodedata
from datetime import date

import pandas as pd


def chave(texto):
    """Texto sem acento e em minúsculas, para reconhecer categorias pela descrição."""
    return unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode().lower().strip()


# Mesma cor para a mesma categoria em todo o app (paleta Okabe-Ito, segura para daltonismo)
CORES = {
    "homem": "#0072B2", "mulher": "#D55E00",
    "branca": "#56B4E9", "preta": "#882255", "parda": "#009E73", "amarela": "#E69F00",
    "indigena": "#CC79A7", "nao informada": "#BBBBBB",
    "a pedido": "#E69F00", "sem justa causa": "#D55E00", "termino de contrato": "#56B4E9",
    "justa causa": "#882255", "outros": "#BBBBBB",
    "admissoes": "#0072B2", "desligamentos": "#D55E00", "saldo": "#009E73",
}
DESTAQUE = "#0072B2"  # mesma cor de primaryColor em .streamlit/config.toml
CINZA, CINZA_CLARO = "#999999", "#D5DAE1"
POSITIVO, NEGATIVO = "#009E73", "#D55E00"
GRUPO_A, GRUPO_B = "#882255", "#0072B2"  # comparador de grupos: A e B sempre com estas cores


def cor(categoria):
    """Cor fixa da categoria (cinza para 'Não identificado' e desconhecidas)."""
    k = chave(categoria)
    return CORES.get(k) or next((v for nome, v in CORES.items() if k.startswith(nome)), CINZA)


def curto(setor):
    """Nome curto do setor CNAE para eixos: 'Comércio, Reparação de…' -> 'Comércio'."""
    nome = str(setor).split(",")[0]
    return nome.split(" e ")[0] if len(nome) > 28 else nome


# ---------- Formatação brasileira ----------

def _br(texto):
    return texto.replace(",", "§").replace(".", ",").replace("§", ".")


def fmt_int(v, sinal=False):
    return "—" if pd.isna(v) else _br(f"{v:{'+' if sinal else ''},.0f}")


def fmt_dec(v, casas=2, sinal=False):
    return "—" if pd.isna(v) else _br(f"{v:{'+' if sinal else ''},.{casas}f}")


def fmt_brl(v):
    return "—" if pd.isna(v) else "R$ " + fmt_dec(v)  # espaço que não quebra linha


def fmt_pct(v, casas=1, sinal=False):
    return "—" if pd.isna(v) else fmt_dec(v * 100, casas, sinal) + "%"


def fmt_abrev(v, sinal=False):
    """1.234.567 -> '1,2 mi'; 45.600 -> '45,6 mil'."""
    if pd.isna(v):
        return "—"
    if abs(v) >= 1e6:
        return fmt_dec(v / 1e6, 1, sinal) + " mi"
    if abs(v) >= 1e3:
        return fmt_dec(v / 1e3, 1, sinal) + " mil"
    return fmt_int(v, sinal)


MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def fmt_periodo(p):
    """Mês vira 'abr/2020'; ano fica '2020'."""
    if isinstance(p, date):  # pd.Timestamp também é date
        return f"{MESES[p.month - 1]}/{p.year}"
    return str(int(p))


# Indicador -> (coluna, função de texto, formato d3 do eixo). Usado nas alternâncias de métrica.
INDICADORES = {
    "Saldo de vagas": ("saldo", lambda v: fmt_abrev(v, True), ",.0f"),
    "Salário médio de admissão": ("salario_adm", fmt_brl, ",.0f"),
    "% a pedido": ("pct_pedido", fmt_pct, ".0%"),
    "% sem justa causa": ("pct_sem_justa", fmt_pct, ".0%"),
    "Desligamentos por admissão": ("razao_desl_adm", fmt_dec, ",.2f"),
}


# ---------- Gráficos ----------

def estilo(fig, titulo, x=None, y=None, xfmt=None, yfmt=None, altura=380, legenda=False):
    """Título-achado, eixos limpos (sem grade pesada), separadores brasileiros e tooltip legível."""
    fig.update_layout(title=dict(text=titulo, font=dict(size=15), x=0, xanchor="left"), separators=",.",
                      height=altura, showlegend=legenda, margin=dict(t=50, l=10, r=10, b=60 if legenda else 10),
                      legend=dict(orientation="h", y=-0.12, yanchor="top", x=0, title=None),
                      hoverlabel=dict(bgcolor="white", font_size=13), plot_bgcolor="white")
    # Texto vazio (e não None) apaga o nome cru da coluna que o plotly.express coloca
    fig.update_xaxes(title_text=x or "", tickformat=xfmt, showgrid=False, zeroline=False)
    fig.update_yaxes(title_text=y or "", tickformat=yfmt, showgrid=True, gridcolor="#EEF0F3", zeroline=False)
    return fig


def _faixa(fig, x0, x1, texto):
    # Anotação separada do vrect: o Plotly falha ao anotar vrect em eixo de datas
    fig.add_vrect(x0=x0, x1=x1, fillcolor=CINZA, opacity=0.12, line_width=0, layer="below")
    fig.add_annotation(x=x1, y=1, xref="x", yref="paper", text=texto, showarrow=False,
                       xanchor="right", yanchor="bottom", font=dict(size=11, color="#666"))


def marcar_provisorio(fig, ultima):
    """Sombreia os 3 últimos meses da série mensal: ainda recebem declarações atrasadas e exclusões."""
    ultima = pd.Timestamp(ultima)
    _faixa(fig, str((ultima - pd.DateOffset(months=2, days=15)).date()),
           str((ultima + pd.DateOffset(days=15)).date()), "provisório")


def marcar_pandemia(fig):
    """Destaca mar–jun/2020, o choque da pandemia (só na série mensal que começa em 2020)."""
    _faixa(fig, "2020-02-15", "2020-06-15", "pandemia")
