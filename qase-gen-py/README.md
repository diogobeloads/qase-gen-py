# qase-gen (Python)

Ferramenta de linha de comando (CLI) em **Python** para extrair Histórias de Usuário (US) e Épicos do **Jira** via API REST v3 e gerar automaticamente arquivos Markdown (`.md`) estruturados com Critérios de Aceitação (`AC`) e Casos de Teste (`TC`), seguindo a **Instrução de Trabalho IT-001** para cadastro no **Qase.io**.

> Porte 1:1 do projeto original em Rust (`qase-gen`). A lógica de parsing, normalização e integração com o Jira foi mantida fiel ao comportamento original.

---

## 📋 Funcionalidades

- **Conexão direta com a API v3 do Jira:** leitura nativa de documentos ADF (_Atlassian Document Format_) e texto puro.
- **Navegação interativa por Projeto e Épico:** lista os Épicos de um projeto no terminal e permite selecionar em lote quais Histórias gerar.
- **Padronização automática (IT-001):**
  - Normaliza títulos no padrão `AC 01` / `TC 01`.
  - Converte blocos Gherkin em PT (`Dado`, `Quando`, `Então`, `E`) para EN (`Given`, `When`, `Then`, `And`).
  - Preenche automaticamente `Pre-conditions` (a partir dos `Given`) e `Post-conditions` (a partir dos `Then`).
  - Vincula TCs ao AC único quando a US tem apenas um critério.
- **Auditoria de pendências:** checklist no final de cada `.md` alertando sobre US sem Épico, cenário sem `Given`, ação composta no `When` e TC sem `Related AC`.
- **Template editável:** layout desacoplado em `templates/qase_it001.md.j2` (Jinja2).

---

## 🔁 Equivalência com o projeto Rust

| Rust               | Python            | Papel                                |
| ------------------ | ----------------- | ------------------------------------ |
| `clap`             | `argparse`        | Parsing de argumentos e variáveis de ambiente |
| `dialoguer`        | `questionary`     | Menus interativos (select / checkbox) |
| `reqwest` + `tokio`| `requests`        | Chamadas HTTP (síncronas, sem async) |
| `tera`             | `Jinja2`          | Renderização do template Markdown    |
| `dotenvy`          | `python-dotenv`   | Leitura do `.env`                    |
| `serde` / structs  | `dataclasses`     | Modelo de dados                      |
| `anyhow`           | exceções próprias | Tratamento de erros                  |

| Arquivo Rust   | Arquivo Python       |
| -------------- | -------------------- |
| `src/main.rs`  | `qase_gen/cli.py`    |
| `src/jira.rs`  | `qase_gen/jira.py`   |
| `src/parser.rs`| `qase_gen/parser.py` |
| `src/model.rs` | `qase_gen/models.py` |

---

## 🛠️ Pré-requisitos

1. **Python 3.9+**
2. **Token de API do Jira (Atlassian):** gere em [id.atlassian.com/manage-profile/security/api-tokens](https://id.atlassian.com/manage-profile/security/api-tokens).

---

## ⚙️ Instalação

```bash
cd qase-gen-py

# (recomendado) ambiente virtual
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt
```

Ou instale como comando global do ambiente:

```bash
pip install -e .
# depois é só chamar: qase-gen
```

Crie o `.env` a partir do modelo:

```bash
cp .env.example .env
```

```env
JIRA_BASE_URL=https://sua-empresa.atlassian.net
JIRA_EMAIL=seu.email@empresa.com
JIRA_API_TOKEN=seu_token_api_atlassian
JIRA_PROJECT_KEY=T64OM
# Opcional: caso os critérios fiquem em um campo customizado do Jira
# JIRA_AC_FIELD=customfield_10035
```

> ⚠️ Não duplique `https://` em `JIRA_BASE_URL` e nunca faça commit do `.env`.

---

## 🚀 Como usar

### 1. Modo interativo (projeto configurado no `.env`)

```bash
python -m qase_gen
```

Ou especificando outro projeto:

```bash
python -m qase_gen --project TX32M
```

### 2. Gerar todas as USs de um Épico

```bash
python -m qase_gen --epic TX32M-12
```

### 3. Gerar uma ou mais USs pela chave

```bash
python -m qase_gen TX32M-45 TX32M-46
```

### 4. Opções adicionais

```bash
python -m qase_gen --help
```

| Flag             | Variável de ambiente | Padrão                           |
| ---------------- | -------------------- | -------------------------------- |
| `--project`, `-p`| `JIRA_PROJECT_KEY`   | —                                |
| `--epic`, `-e`   | —                    | —                                |
| `--jira-url`     | `JIRA_BASE_URL`      | — (obrigatório)                  |
| `--jira-email`   | `JIRA_EMAIL`         | — (obrigatório)                  |
| `--jira-token`   | `JIRA_API_TOKEN`     | — (obrigatório)                  |
| `--ac-field`     | `JIRA_AC_FIELD`      | —                                |
| `--template`     | —                    | `templates/qase_it001.md.j2`     |
| `--out-dir`, `-o`| —                    | `./saida_qase`                   |

Os arquivos são salvos em `./saida_qase/` no formato `<CHAVE-DA-US>.md` (ex.: `TX32M-45.md`).

---

## 🧪 Testes

```bash
python tests/test_smoke.py
```

Os testes mockam a API do Jira e validam o parser (ADF, Gherkin PT/EN, seções) e a renderização completa do Markdown.

---

## 📂 Estrutura do projeto

```text
qase-gen-py/
├── .env.example
├── .gitignore
├── pyproject.toml
├── requirements.txt
├── README.md
├── templates/
│   └── qase_it001.md.j2      # Template Markdown editável (padrão Edge IT-001)
├── tests/
│   └── test_smoke.py
└── qase_gen/
    ├── __init__.py
    ├── __main__.py           # python -m qase_gen
    ├── cli.py                # CLI e navegação interativa
    ├── jira.py               # Integração REST API v3 e consultas JQL
    ├── parser.py             # Extração de ADF e parser de cenários Gherkin
    └── models.py             # Estruturas de dados do documento Qase
```

---

## 📝 Nota sobre o template

No repositório Rust original, o arquivo `templates/qase_it001.tera` estava **truncado**: terminava no meio do bloco Gherkin dos Critérios de Aceitação (linha 33) e tinha um script de shell colado logo em seguida. Por isso faltavam a seção **Test Cases** e o **Checklist de Pendências** descritos no README original.

O template Jinja2 deste porte reconstrói essas duas seções a partir da documentação do IT-001. Revise `templates/qase_it001.md.j2` para ajustar o layout ao padrão exato da sua equipe.
