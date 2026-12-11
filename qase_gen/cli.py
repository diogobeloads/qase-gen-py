"""CLI e navegação interativa (equivalente a src/main.rs)."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Optional, Sequence

import questionary
from dotenv import load_dotenv
from jinja2 import Environment, StrictUndefined

from .jira import (
    JiraConfig,
    JiraError,
    buscar_e_montar_documento,
    listar_epicos_do_projeto,
    listar_us_do_epico,
)


class ErroCLI(RuntimeError):
    """Erro previsto de uso, exibido sem traceback."""


def _montar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="qase-gen",
        description=(
            "CLI em Python para extrair Histórias de Usuário do Jira e gerar "
            "arquivos .md padronizados para o Qase.io"
        ),
    )
    parser.add_argument(
        "issues",
        nargs="*",
        help="Chaves diretas das Histórias de Usuário (ex: PROJ-123 PROJ-124)",
    )
    parser.add_argument(
        "-p", "--project",
        default=os.environ.get("JIRA_PROJECT_KEY"),
        help="Chave do projeto Jira para seleção interativa (env: JIRA_PROJECT_KEY)",
    )
    parser.add_argument(
        "-e", "--epic",
        help="Chave do Épico para gerar todas as Histórias vinculadas (ex: PROJ-10)",
    )
    parser.add_argument(
        "--jira-url",
        default=os.environ.get("JIRA_BASE_URL"),
        help="URL base do Jira (env: JIRA_BASE_URL)",
    )
    parser.add_argument(
        "--jira-email",
        default=os.environ.get("JIRA_EMAIL"),
        help="E-mail da conta Atlassian (env: JIRA_EMAIL)",
    )
    parser.add_argument(
        "--jira-token",
        default=os.environ.get("JIRA_API_TOKEN"),
        help="API Token do Jira (env: JIRA_API_TOKEN)",
    )
    parser.add_argument(
        "--ac-field",
        default=os.environ.get("JIRA_AC_FIELD"),
        help="Campo customizado de Acceptance Criteria (env: JIRA_AC_FIELD)",
    )
    parser.add_argument(
        "--template",
        type=Path,
        default=Path("templates/qase_it001.md.j2"),
        help="Caminho do template Jinja2",
    )
    parser.add_argument(
        "-o", "--out-dir",
        type=Path,
        default=Path("./saida_qase"),
        help="Diretório de saída dos arquivos .md",
    )
    return parser


def _exigir_credenciais(args: argparse.Namespace) -> None:
    faltando = [
        nome
        for nome, valor in (
            ("--jira-url / JIRA_BASE_URL", args.jira_url),
            ("--jira-email / JIRA_EMAIL", args.jira_email),
            ("--jira-token / JIRA_API_TOKEN", args.jira_token),
        )
        if not valor
    ]
    if faltando:
        raise ErroCLI(
            "Credenciais ausentes: " + ", ".join(faltando)
            + ". Preencha o arquivo .env ou informe via linha de comando."
        )


def _selecionar_issues(cfg: JiraConfig, args: argparse.Namespace) -> list[str]:
    if args.issues:
        return list(args.issues)

    if args.epic:
        print(f"Buscando Histórias do Épico {args.epic}...")
        return [u.key for u in listar_us_do_epico(cfg, args.epic)]

    if args.project:
        print(f"Carregando Épicos do projeto {args.project}...")
        epicos = listar_epicos_do_projeto(cfg, args.project)
        if not epicos:
            raise ErroCLI(f"Nenhum Épico encontrado no projeto {args.project}")

        escolha = questionary.select(
            "Selecione o Épico (use as setas e Enter)",
            choices=[questionary.Choice(title=str(e), value=e) for e in epicos],
        ).ask()
        if escolha is None:
            raise ErroCLI("Seleção cancelada.")

        us_list = listar_us_do_epico(cfg, escolha.key)
        if not us_list:
            raise ErroCLI(f"Nenhuma História encontrada no Épico {escolha.key}")

        selecionadas = questionary.checkbox(
            "Selecione as USs para gerar (Espaço marca/desmarca, Enter confirma)",
            choices=[questionary.Choice(title=str(u), value=u.key) for u in us_list],
        ).ask()
        if selecionadas is None:
            raise ErroCLI("Seleção cancelada.")
        return list(selecionadas)

    raise ErroCLI(
        "Informe ao menos uma US (ex: PROJ-123), --epic <CHAVE> ou --project <PROJETO>"
    )


def executar(argv: Optional[Sequence[str]] = None) -> int:
    load_dotenv()
    args = _montar_parser().parse_args(argv)
    _exigir_credenciais(args)

    try:
        template_str = args.template.read_text(encoding="utf-8")
    except OSError as exc:
        raise ErroCLI(f"Não foi possível ler o template em {args.template}: {exc}") from exc

    env = Environment(undefined=StrictUndefined, keep_trailing_newline=True)
    template = env.from_string(template_str)

    cfg = JiraConfig(
        base_url=args.jira_url,
        email=args.jira_email,
        api_token=args.jira_token,
        custom_field_ac=args.ac_field,
    )

    issues_alvo = _selecionar_issues(cfg, args)
    if not issues_alvo:
        print("Nenhuma US selecionada.")
        return 0

    args.out_dir.mkdir(parents=True, exist_ok=True)

    for issue_key in issues_alvo:
        print(f"Processando {issue_key}...")
        doc = buscar_e_montar_documento(cfg, issue_key)

        markdown = template.render(doc=doc.to_dict())
        caminho_saida = args.out_dir / f"{doc.jira_issue}.md"
        caminho_saida.write_text(markdown, encoding="utf-8")
        print(f"Gerado: {caminho_saida}")

    return 0


def main() -> int:
    try:
        return executar()
    except (ErroCLI, JiraError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nCancelado.", file=sys.stderr)
        return 130
