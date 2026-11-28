# Front-end analítico (Streamlit)

App **somente leitura** sobre o banco `defaultdb` (PostgreSQL no Aiven) com os totais do Novo CAGED 2020–2025.
Ele mostra onde está a rotatividade, quem é mais afetado e como isso mudou ao longo do período.

## Como rodar

Na raiz do repositório:

```bash
pip install -r front/requirements.txt
streamlit run front/app.py
```

As credenciais são lidas de `Tratamento/.env` (o mesmo arquivo do `importar_aiven.py`). Ele precisa ter `DB_HOST`,
`DB_PORT`, `DB_USER` e `DB_PASSWORD`. O banco é sempre o `defaultdb`, independentemente do `DB_NAME`.
Se não houver `.env`, copie `front/.streamlit/secrets.toml.example` para `front/.streamlit/secrets.toml` e preencha.
Os dois arquivos ficam fora do Git.

## Seções

Menu no topo com 4 seções. Todas seguem o mesmo padrão: pergunta → frase-manchete gerada dos dados → 4 KPIs com
variação e minilinha anual → até 3 gráficos → "Detalhes" (tabela e CSV). A barra de filtros do topo (período,
região, sexo, raça/cor) vale para todas e persiste ao trocar de seção. "Como ler estes dados" abre a metodologia
e o card de validação dos totais.

| Seção | Pergunta | Interação | Tabela |
|---|---|---|---|
| Panorama | Quanto emprego foi criado, e quando? | Série mensal com 3 métricas | `fato_movimentacao` |
| Rotatividade | Em que setores as pessoas mais saem, e por quê? | Clique no ranking foca o setor; dispersão animada 2020→2025 | `fato_movimentacao` |
| Desigualdades | Gênero, raça/cor e interseção: quem entra, sai e quanto ganha? | Comparador Grupo A × Grupo B (sexo × raça/cor) | `fato_movimentacao` |
| Território e Idade | Como muda por estado, região e faixa etária? | Clique no mapa foca a UF; 4 métricas no mapa | as duas |

Código: `app.py` (menu e barra), `secoes/` (uma por seção), `core/queries.py` (consultas), `core/ui.py` (blocos
comuns), `core/filters.py` (barra), `core/charts.py` (cores e formato brasileiro), `core/metodologia.py`.

## Segurança e desempenho

- Somente `SELECT`. Além disso, a sessão é aberta com `default_transaction_read_only=on`, então o próprio Postgres
  recusa qualquer escrita. A conexão usa SSL (`sslmode=require`).
- Uma consulta parametrizada por seção (`core/queries.py: cubo`): um CTE agrega a tabela fato uma vez e um
  `GROUPING SETS` soma esse resultado pequeno em vários níveis. Cliques e trocas de métrica só selecionam linhas
  já em cache (1 hora) e rodam em `st.fragment`, sem nova consulta. Território e Idade faz as duas consultas em
  paralelo. O card de validação só consulta o banco quando "Como ler estes dados" é aberto.
- A primeira carga depende do Aiven (plano grátis): cada varredura de `fato_movimentacao` leva de 1 a 4 s.
- O mapa usa `front/assets/br_uf.geojson` ([click_that_hood](https://github.com/codeforgermany/click_that_hood),
  propriedade `sigla`). Sem esse arquivo, a página mostra barras no lugar do mapa.
