"""Conexão somente leitura com o PostgreSQL do Aiven (banco defaultdb, SSL)."""
import os
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import bindparam, create_engine, text
from sqlalchemy.engine import URL

# Mesmo .env usado por Tratamento/importar_aiven.py
load_dotenv(Path(__file__).resolve().parents[2] / "Tratamento" / ".env")

CREDENCIAIS = ("DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD")


def _credencial(nome):
    """Lê a credencial do .env/variável de ambiente e, se não houver, do st.secrets."""
    valor = os.getenv(nome)
    if valor:
        return valor
    try:
        return st.secrets[nome]
    except Exception:
        return None


@st.cache_resource
def engine():
    """Engine único (cacheado). A sessão é aberta em modo somente leitura no próprio Postgres."""
    valores = {nome: _credencial(nome) for nome in CREDENCIAIS}
    faltando = [nome for nome, valor in valores.items() if not valor]
    if faltando:
        raise RuntimeError("Credenciais ausentes: " + ", ".join(faltando))
    url = URL.create("postgresql+psycopg2", username=valores["DB_USER"], password=valores["DB_PASSWORD"],
                     host=valores["DB_HOST"], port=int(valores["DB_PORT"]), database="defaultdb")
    return create_engine(url, pool_pre_ping=True, connect_args={
        "sslmode": "require",
        "options": "-c default_transaction_read_only=on -c statement_timeout=120000",
    })


@st.cache_data(ttl=3600, show_spinner="Buscando os dados no banco (a primeira carga leva alguns segundos)...")
def _consultar(sql, params):
    # Tuplas viram IN (...) com um parâmetro por valor (nunca texto concatenado)
    listas = [bindparam(nome, expanding=True) for nome, valor in params.items() if isinstance(valor, tuple)]
    with engine().connect() as conexao:
        return pd.read_sql(text(sql).bindparams(*listas), conexao, params=params)


def consulta(sql, params=None):
    """Executa um SELECT parametrizado; se o banco falhar, mostra mensagem clara e para a página."""
    try:
        return _consultar(sql, params or {})
    except Exception as erro:
        st.error("Não foi possível consultar o banco. O banco pode estar desligado (plano grátis do Aiven). "
                 "Ligue o serviço no console e recarregue a página. Se continuar, confira as credenciais em "
                 "`Tratamento/.env` (DB_HOST, DB_PORT, DB_USER, DB_PASSWORD).")
        with st.expander("Detalhe técnico"):
            st.code(str(erro)[:800])
        st.stop()
