"""Conteúdo do popover 'Como ler estes dados': regras, indicadores, limitações e o card de validação."""
import pandas as pd
import streamlit as st

from core import charts as ch
from core.queries import totais_gerais

# Totais de referência do projeto (DOCUMENTO_EXPLICATIVO.md), em milhões e com as casas publicadas
REFERENCIA = {"admissoes": (134.8, 1), "desligamentos": (125.8, 1), "saldo": (9.02, 2)}
ROTULOS = {"admissoes": "Admissões", "desligamentos": "Desligamentos", "saldo": "Saldo"}


def mostrar():
    st.markdown("""
**Fonte.** Microdados do Novo CAGED (MTE), jan/2020 a dez/2025: arquivos MOV + FOR − EXC, somados pela competência
da movimentação, a mesma conta do MTE. O banco guarda só totais agregados.

**Saldo** = admissões − desligamentos. **Salário médio de admissão** = soma dos salários válidos ÷ nº de salários
válidos (0,3 a 150 salários mínimos), em valores nominais.

**Rotatividade.** O CAGED não traz o estoque de vínculos, então a taxa de rotatividade clássica não pode ser
calculada. Usamos três indicadores substitutos:
- **% a pedido**: desligamentos pedidos pelo trabalhador ÷ desligamentos (saída voluntária);
- **% sem justa causa**: demissões sem justa causa ÷ desligamentos (saída involuntária);
- **Desligamentos por admissão**: acima de 1, perde-se mais vagas do que se cria.

**Limitações.** Faixa etária não cruza com setor nem com motivo de saída (estão em tabelas diferentes). Os 3 últimos
meses são provisórios. “Não identificado” entra nos totais para eles baterem com os oficiais.
""")
    st.markdown("**Validação: totais do banco × referência do projeto**")
    totais = totais_gerais().set_index("tabela")
    linhas = []
    for medida, (ref, casas) in REFERENCIA.items():
        mov, perfil = totais.loc["fato_movimentacao", medida], totais.loc["fato_perfil", medida]
        linhas.append({
            "Indicador": ROTULOS[medida],
            "fato_movimentacao": ch.fmt_int(mov, sinal=medida == "saldo"),
            "fato_perfil": ch.fmt_int(perfil, sinal=medida == "saldo"),
            "Referência": ch.fmt_dec(ref, casas) + " mi",
            "Confere": "✅" if mov == perfil and round(mov / 1e6, casas) == ref else "❌",
        })
    tabela = pd.DataFrame(linhas)
    st.table(tabela.set_index("Indicador"))
    if (tabela["Confere"] == "✅").all():
        st.success("Os totais das duas tabelas fato são iguais entre si e batem com a referência.")
    else:
        st.error("Algum total diverge da referência: confira a carga com sql/AUDITORIA_FINAL.sql.")
