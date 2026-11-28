"""Único lugar com CSS customizado do app (chamado uma vez no app.py, vale para todas as seções)."""
import streamlit as st

# Seletores conferidos no DOM do Streamlit 1.67 (data-testid estáveis, não as classes geradas st-emotion-cache-*):
# - stTopNav: o <nav> do menu de st.navigation(position="top"), que ocupa toda a largura do header (60 px de altura)
# - stMainBlockContainer: o contêiner do conteúdo; o padding precisa ser maior que o header fixo, senão o título
#   fica por baixo dele
CSS = """
<style>
[data-testid="stTopNav"] { justify-content: center; }
[data-testid="stMainBlockContainer"] { padding-top: 5rem; }
</style>
"""


def aplicar_estilo():
    st.html(CSS)
