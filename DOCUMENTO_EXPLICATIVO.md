# Documento explicativo do projeto

**Dinâmica do emprego formal e turnover setorial no Brasil, com recortes por sexo e raça/cor (2020 a 2025)**

Disciplina de Big Data e Analytics. Tema ligado aos ODS 5 (igualdade de gênero) e ODS 18 (igualdade étnico-racial).

Este documento explica o projeto em linguagem simples: o que foi feito, por que e como. Os detalhes técnicos completos estão no [README](README.md) e no [Relatório Técnico](Tratamento/RELATORIO_TECNICO_FASE_2.md).

---

## 1. O projeto em poucas palavras

O governo publica todo mês um registro de cada contratação e de cada demissão com carteira assinada no Brasil. É o **Novo CAGED**. São centenas de milhões de linhas, grandes demais para analisar diretamente.

Neste projeto, nós:

1. **baixamos** seis anos desses dados (janeiro de 2020 a dezembro de 2025);
2. **limpamos e organizamos** as informações com programas em Python;
3. **resumimos** os dados, transformando 261,7 milhões de linhas em cerca de 2,2 milhões de linhas de totais;
4. **guardamos** o resultado em um banco de dados na nuvem (PostgreSQL no Aiven);
5. **descrevemos a infraestrutura como código** (Terraform) e **conferimos** os números com os dados oficiais do Ministério do Trabalho.

O resultado é uma base pronta para responder perguntas como:

- Em quais setores as pessoas mais pedem demissão ou são mais demitidas?
- Homens e mulheres são contratados e demitidos na mesma proporção?
- Como o emprego formal de pessoas pretas, pardas e brancas evoluiu de 2020 a 2025?
- Qual é o salário médio de admissão por estado, sexo ou raça/cor?

---

## 2. Conceitos básicos

| Termo | Significado |
|---|---|
| **CAGED** | Cadastro Geral de Empregados e Desempregados, mantido pelo Ministério do Trabalho e Emprego (MTE). |
| **Movimentação** | Uma admissão (contratação) ou um desligamento (saída do emprego). |
| **Saldo** | Admissões menos desligamentos. Saldo positivo quer dizer que foram criadas vagas. |
| **Turnover** | Rotatividade, ou seja, a frequência com que as pessoas entram e saem dos empregos. |
| **Competência** | O mês a que a movimentação se refere (exemplo: janeiro de 2024). |
| **Microdados** | Os dados na forma mais detalhada, com uma linha por movimentação. |
| **Banco de dados** | Um sistema que guarda tabelas e permite consultá-las com a linguagem SQL. |
| **Nuvem** | Um servidor de uma empresa (aqui, o Aiven) acessado pela internet, no lugar de um computador próprio. |
| **Terraform** | Uma ferramenta que descreve a infraestrutura (o servidor do banco) em arquivos de texto, de forma reproduzível. |

---

## 3. De onde vêm os dados

Os dados são públicos e vêm do portal PDET do Ministério do Trabalho. Todo mês o ministério publica três arquivos:

| Arquivo | O que contém | Exemplo |
|---|---|---|
| **MOV** | Movimentações informadas no prazo | Contratação de março informada em março |
| **FOR** | Movimentações informadas com atraso | Contratação de março informada só em maio |
| **EXC** | Movimentações que a empresa cancelou | Uma demissão registrada por engano |

No total, usamos **212 arquivos compactados (3,1 GB)**, com **261.674.712 linhas**.

Os dados **não têm nome, CPF ou qualquer informação que identifique uma pessoa ou empresa**. Cada linha traz só características como estado, setor, sexo, raça/cor, idade, salário e tipo de movimentação.

---

## 4. Como os dados foram tratados

O tratamento é feito pelo programa `Tratamento/scripts/tratar_dados.py`. Os arquivos originais nunca são alterados. Os principais desafios e as soluções adotadas:

**Volume muito grande.** Um único mês tem até 4,4 milhões de linhas. O programa lê cada arquivo em pedaços de 500 mil linhas e só as 10 colunas necessárias, para não esgotar a memória do computador.

**Mês certo.** O mês no nome do arquivo é o mês em que a informação foi enviada, não o mês em que a contratação aconteceu. Por isso usamos sempre a coluna que indica o mês real da movimentação.

**Juntar as três fontes.** O total correto de cada mês é **MOV + FOR − EXC**: soma-se o que chegou no prazo e com atraso, e subtrai-se o que foi cancelado. É a mesma conta que o Ministério faz.

**Linhas repetidas não são apagadas.** Como não existe identificação das pessoas, duas linhas iguais podem ser duas pessoas diferentes com o mesmo perfil (por exemplo, dois auxiliares contratados no mesmo dia, na mesma cidade e com o mesmo salário).

**Informações faltando ou erradas.** Em vez de jogar fora, o registro vai para a categoria "Não identificado". Assim os totais continuam batendo com os oficiais.

**Salários estranhos.** Existem salários zerados ou de mais de R$ 20 milhões. Todas as movimentações são contadas, mas, para calcular a média salarial, só entram salários entre 0,3 e 150 salários mínimos, o mesmo critério do Ministério.

**Organização das informações.** As idades foram agrupadas em faixas (14–17, 18–24, 25–29, 30–39, 40–49, 50–64 e 65+). Os motivos de desligamento foram agrupados em: sem justa causa, a pedido, término de contrato, justa causa e outros.

**Resumo dos dados.** Em vez de guardar as 261,7 milhões de linhas, guardamos **totais por combinação de características**. Por exemplo: "em janeiro de 2024, na Bahia, no comércio, mulheres pardas tiveram X admissões, Y desligamentos e soma de salários Z". Isso é suficiente para todas as análises do tema e cabe em um banco pequeno na nuvem.

---

## 5. Como o banco de dados foi organizado

Usamos um **modelo em estrela**, comum em projetos de análise de dados. Ele tem dois tipos de tabela:

- **Tabelas fato:** guardam os números (quantidade de admissões, desligamentos, saldo, soma de salários e de horas).
- **Tabelas de dimensão:** guardam as descrições dos códigos (por exemplo, código 29 = Bahia, região Nordeste).

```
                 dim_uf        dim_setor
                    \             /
   dim_sexo ——— fato_movimentacao ——— dim_tipo_movimentacao
                    /
           dim_raca_cor

                 dim_uf        dim_sexo
                    \             /
   dim_raca_cor ——— fato_perfil ——— dim_faixa_etaria
```

| Tabela | Para que serve | Linhas |
|---|---|---|
| `fato_movimentacao` | Números por mês, estado, setor, sexo, raça/cor e tipo de movimentação | 1.875.754 |
| `fato_perfil` | Números por mês, estado, sexo, raça/cor e faixa etária | 312.896 |
| `controle_carga` | Um registro por arquivo original, para saber o que foi carregado | 212 |
| `dim_uf` | Estados, siglas e regiões | 28 |
| `dim_setor` | Setores da economia (CNAE) | 22 |
| `dim_sexo` | Categorias de sexo | 3 |
| `dim_raca_cor` | Categorias de raça/cor | 7 |
| `dim_faixa_etaria` | Faixas de idade | 8 |
| `dim_tipo_movimentacao` | Tipos de admissão e desligamento | 18 |

**Por que duas tabelas fato?** Uma única tabela com todas as características ao mesmo tempo teria mais de 19 milhões de linhas e mais de 1 GB, o que não caberia bem no plano usado. Separando em duas, o banco ficou com **361 MB**. A consequência é que não dá para cruzar faixa etária com setor.

---

## 6. Onde os dados ficam guardados

| Item | Valor |
|---|---|
| Serviço | PostgreSQL gerenciado pelo Aiven |
| Local do servidor | DigitalOcean, Nova York |
| Plano | Developer: 1 CPU, 1 GB de memória, 8 GB de armazenamento |
| Tamanho do banco | 361 MB |
| Conexão | Sempre criptografada (SSL) |

O servidor foi criado pelo site do Aiven e depois descrito em **Terraform** (pasta `infra/terraform/`). Isso permite recriá-lo da mesma forma em outro ambiente. O comando `terraform plan` respondeu "No changes", o que confirma que o código descreve exatamente o servidor em uso. O código também tem uma trava que impede apagar o banco por acidente.

Os arquivos tratados (424 CSVs) também estão disponíveis para download na [Release v2.0-dados-tratados](https://github.com/joao1henrique/Tratamento/releases/tag/v2.0-dados-tratados) do GitHub.

---

## 7. Segurança

- **Nenhuma senha ou chave de acesso está no repositório.** Elas ficam em um arquivo `.env` ou em variáveis de ambiente, só no computador de quem executa. O repositório traz apenas modelos vazios (`.env.example` e `terraform.tfvars.example`).
- **O histórico do Git foi conferido** e não contém senhas.
- **A conexão com o banco é criptografada.**
- **Há proteção contra erros:** o programa de carga se recusa a rodar se o banco já tiver dados, para não duplicar nada.
- **LGPD:** os dados públicos não identificam pessoas, e o banco guarda só totais, nunca registros individuais.

---

## 8. Os números estão certos?

Fizemos três tipos de conferência:

1. **Nada se perdeu.** A soma de admissões e desligamentos no banco é 260.563.054, exatamente o total de linhas MOV + FOR − EXC.
2. **O banco está consistente.** Não há meses vazios, saldos com conta errada ou estados sem descrição. As duas tabelas fato têm os mesmos totais: 134,8 milhões de admissões, 125,8 milhões de desligamentos e saldo de 9,02 milhões de vagas no período.
3. **Os números batem com os oficiais.** Comparando com o saldo divulgado pelo Ministério, a diferença foi **zero** em quase todos os meses testados. As pequenas diferenças têm explicação: o Ministério republicou dados de 2021 e continua recebendo ajustes dos meses mais recentes.

As imagens das conferências estão em `Tratamento/evidencias/`.

---

## 9. Como executar o projeto

Resumo dos passos (as instruções detalhadas estão no [README](README.md), seção 7):

1. **Preparar o banco na nuvem:** na pasta `infra/terraform`, configurar o token do Aiven e rodar `terraform init` e `terraform plan`.
2. **Configurar a conexão:** copiar `.env.example` para `.env`, preencher os dados do banco e instalar as bibliotecas com `pip install -r requirements.txt`.
3. **Tratar os dados:** colocar os arquivos do CAGED na pasta `BasesDados/` e rodar `python scripts/tratar_dados.py` (cerca de 25 minutos).
4. **Criar as tabelas:** executar `sql/criar_tabelas.sql`. **Atenção:** esse arquivo apaga as tabelas existentes, então nunca deve ser executado em um banco que já tem dados.
5. **Carregar os dados:** rodar `python importar_aiven.py` (cerca de 7 minutos).
6. **Conferir:** executar as consultas de `sql/AUDITORIA_FINAL.sql`.

---

## 10. Limitações

- Não é possível cruzar faixa etária com setor, nem analisar escolaridade.
- Os meses mais recentes ainda podem mudar, porque o Ministério continua recebendo informações atrasadas e cancelamentos.
- A média salarial inclui trabalhadores intermitentes, que o Ministério exclui da média oficial. Pode haver pequena diferença.
- O filtro de salário usa um único salário mínimo por ano.

---

## 11. Tecnologias usadas

| Tecnologia | Uso no projeto |
|---|---|
| Python (pandas, SQLAlchemy, psycopg2, py7zr, python-dotenv) | Descompactar, ler, limpar, resumir e carregar os dados |
| PostgreSQL | Banco de dados onde a base tratada fica guardada |
| Aiven | Serviço de nuvem que hospeda o PostgreSQL |
| Terraform | Descrição da infraestrutura como código |
| Git e GitHub | Controle de versões e publicação do código |
