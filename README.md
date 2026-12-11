<h1 align="center">qase-gen</h1>

<p align="center">
  Gere arquivos Markdown no padrão <strong>Edge IT-001</strong> a partir de Histórias de Usuário do Jira, prontos para importar no <strong>Qase.io</strong>.
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white">
  <img alt="Jira API" src="https://img.shields.io/badge/Jira-REST%20API%20v3-0052CC?logo=jira&logoColor=white">
  <img alt="Qase" src="https://img.shields.io/badge/Qase.io-IT--001-6C5CE7">
  <img alt="Licença" src="https://img.shields.io/badge/licen%C3%A7a-MIT-green">
</p>

---

## O problema

Transcrever Critérios de Aceitação e Casos de Teste do Jira para o Qase.io é um trabalho manual, repetitivo e propenso a inconsistências: cada QA escreve o Gherkin de um jeito, as pré-condições se perdem e a rastreabilidade entre AC e TC some.

O `qase-gen` lê a US direto da API do Jira, interpreta os cenários Gherkin (em português ou inglês), normaliza tudo no padrão IT-001 e cospe um `.md` pronto para importação — com um checklist de auditoria apontando o que ficou pendente na escrita da história.

---

## Funcionalidades

- **Leitura nativa da API v3 do Jira** — interpreta documentos ADF (_Atlassian Document Format_) e texto puro, sem plugins intermediários.
- **Navegação interativa** — lista os Épicos do projeto no terminal, você escolhe com as setas e marca as USs desejadas com `Espaço`.
- **Gherkin bilíngue** — reconhece `Dado`/`Quando`/`Então`/`E`/`Mas` e normaliza para `Given`/`When`/`Then`/`And`.
- **Preenchimento automático** — deriva `Pre-conditions` dos `Given` e `Post-conditions` dos `Then`, com limpeza de ruído (`que ...`, `o sistema deve ...`) e capitalização consistente.
- **Rastreabilidade AC ↔ TC** — quando a US tem um único Critério de Aceitação, todos os Casos de Teste sem vínculo explícito são associados a ele automaticamente.
- **Checklist de auditoria** — ao final de cada arquivo, aponta: US sem Épico vinculado, cenário sem `Given`, ação composta no `When` e TC sem `Related AC`.
- **Template editável** — o layout vive em `templates/qase_it001.md.j2` (Jinja2), desacoplado do código.

---

## Exemplo de saída

A partir de uma descrição de US como esta no Jira:

```gherkin
AC 1: Scenario: Garantir unicidade do e-mail
Dado que o usuário informa um e-mail já cadastrado
E que o formulário está válido
Quando ele confirma o cadastro
Então o sistema deve exibir mensagem de erro
```

O `qase-gen` gera `PROJ-45.md`:

```markdown
---
jira_issue: PROJ-45
epic: "EP10 - Onboarding"
us_title: "Cadastro de usuário"
---

## AC01 - Scenario: Garantir unicidade do e-mail

### Pre-conditions
O usuário informa um e-mail já cadastrado.
O formulário está válido.

### Post-conditions
Exibir mensagem de erro.

### Gherkin
...

# Checklist de Pendências (auditoria automática)
- [ ] TC01 (Cadastro duplicado): ação composta no 'When' — quebre em passos separados.
```

---

## Instalação

**Pré-requisitos:** Python 3.9+ e um [token de API da Atlassian](https://id.atlassian.com/manage-profile/security/api-tokens).

```bash
git clone https://github.com/SEU-USUARIO/qase-gen.git
cd qase-gen

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt
```

Para instalar como comando do sistema (`qase-gen` em vez de `python -m qase_gen`):

```bash
pip install -e .
```

---

## Configuração

Crie o `.env` a partir do modelo:

```bash
cp .env.example .env
```

```env
JIRA_BASE_URL=https://sua-empresa.atlassian.net
JIRA_EMAIL=seu.email@empresa.com
JIRA_API_TOKEN=seu_token_api_atlassian
JIRA_PROJECT_KEY=TX32M

# Opcional: se os Critérios de Aceitação ficam em um campo customizado
# JIRA_AC_FIELD=customfield_10035
```

> **Atenção:** não duplique `https://` em `JIRA_BASE_URL` e nunca faça commit do `.env` — ele já está protegido pelo `.gitignore`.

---

## Uso

### Modo interativo

Lista os Épicos de `JIRA_PROJECT_KEY` e permite selecionar as USs em lote:

```bash
python -m qase_gen
```

### Por projeto, épico ou chave direta

```bash
python -m qase_gen --project TX32M      # menu interativo de outro projeto
python -m qase_gen --epic TX32M-12      # todas as USs de um épico
python -m qase_gen TX32M-45 TX32M-46    # USs específicas
```

### Opções

| Flag              | Variável de ambiente | Padrão                       |
| ----------------- | -------------------- | ---------------------------- |
| `--project`, `-p` | `JIRA_PROJECT_KEY`   | —                            |
| `--epic`, `-e`    | —                    | —                            |
| `--jira-url`      | `JIRA_BASE_URL`      | **obrigatório**              |
| `--jira-email`    | `JIRA_EMAIL`         | **obrigatório**              |
| `--jira-token`    | `JIRA_API_TOKEN`     | **obrigatório**              |
| `--ac-field`      | `JIRA_AC_FIELD`      | —                            |
| `--template`      | —                    | `templates/qase_it001.md.j2` |
| `--out-dir`, `-o` | —                    | `./saida_qase`               |

Os arquivos são salvos em `./saida_qase/` no formato `<CHAVE-DA-US>.md` (ex.: `TX32M-45.md`).

---

## Como a US deve estar escrita

O parser reconhece cenários nos formatos abaixo (com ou sem `#`, `AC`/`CA`/`TC`/`CT`, numeração e acentuação):

```
## AC 1: Scenario: <título>
### Pre-conditions
### Post-conditions
### Parameters
### Related AC:
### Gherkin
```

A separação entre Critérios de Aceitação e Casos de Teste é feita pelo primeiro marcador encontrado: `# Test Cases`, `Test Cases` ou `Casos de Teste`. Tudo antes vira AC, tudo depois vira TC.

Quando as seções explícitas não existem, o `qase-gen` deriva `Pre-conditions` e `Post-conditions` diretamente dos passos Gherkin.

---

## Estrutura do projeto

```text
qase-gen/
├── .env.example
├── .gitignore
├── pyproject.toml
├── requirements.txt
├── templates/
│   └── qase_it001.md.j2      # Template Markdown editável (padrão IT-001)
├── tests/
│   └── test_smoke.py
└── qase_gen/
    ├── __main__.py           # python -m qase_gen
    ├── cli.py                # CLI e navegação interativa
    ├── jira.py               # Integração REST API v3 e consultas JQL
    ├── parser.py             # Extração de ADF e parser de cenários Gherkin
    └── models.py             # Estruturas de dados do documento Qase
```

---

## Testes

```bash
python tests/test_smoke.py
```

A suíte mocka a API do Jira e cobre extração de ADF, separação AC/TC, conversão de Gherkin PT→EN, geração de pré e pós-condições e a renderização completa do Markdown.

---

## Solução de problemas

| Mensagem                                             | Causa provável                                                                 |
| ---------------------------------------------------- | ------------------------------------------------------------------------------ |
| `Could not open requirements file`                   | Você está fora da pasta do projeto — rode `cd qase-gen` antes.                  |
| `Credenciais ausentes: ...`                          | `.env` não existe ou está incompleto. Copie o `.env.example` e preencha.        |
| `Informe ao menos uma US, --epic ou --project`       | `JIRA_PROJECT_KEY` está comentado no `.env`, ou passe `--project` na chamada.    |
| `Jira retornou erro HTTP (401/403)`                  | Token inválido/expirado ou e-mail diferente do dono do token.                   |
| `Jira retornou erro HTTP (404)`                      | Chave da issue incorreta ou `JIRA_BASE_URL` com `https://` duplicado.           |
| Arquivo gerado sem Casos de Teste                    | A descrição da US não tem o marcador `# Test Cases` / `Casos de Teste`.         |

---

## Contribuindo

1. Faça um fork e crie uma branch: `git checkout -b feat/minha-melhoria`
2. Rode os testes: `python tests/test_smoke.py`
3. Faça o commit: `git commit -m "feat: descreve a melhoria"`
4. Abra um Pull Request descrevendo o cenário de uso.

Ajustes de layout do Markdown geralmente não exigem mudança de código — edite `templates/qase_it001.md.j2`.

---

## Licença

Distribuído sob a licença MIT. Veja `LICENSE` para mais detalhes.
