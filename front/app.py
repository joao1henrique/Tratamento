"""Emprego formal no Brasil, 2020–2025 (Novo CAGED): turnover, gênero e raça/cor.

Ponto de entrada: menu de 4 seções no topo, barra de filtros comum a todas e o popover de metodologia.
Rodar na raiz do repositório: streamlit run front/app.py
"""
import streamlit as st

from core import filters, metodologia
from core.style import aplicar_estilo

st.set_page_config(page_title="Emprego formal no Brasil · Novo CAGED 2020–2025", page_icon="📊", layout="wide")

secoes = st.navigation([
    st.Page("secoes/panorama.py", title="Panorama", default=True),
    st.Page("secoes/rotatividade.py", title="Rotatividade"),
    st.Page("secoes/desigualdades.py", title="Desigualdades"),
    st.Page("secoes/territorio.py", title="Território e Idade"),
], position="top")

aplicar_estilo()
st.markdown("#### Emprego formal no Brasil, 2020–2025")
filters.barra(metodologia.mostrar)
secoes.run()
