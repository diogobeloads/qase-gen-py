"""Extração de ADF e parser de cenários Gherkin (equivalente a src/parser.rs)."""

from __future__ import annotations

import re
from typing import Any, Optional

from .models import CenarioQase

# Tipos de nó ADF que encerram um "bloco" e, portanto, geram quebra de linha.
_TIPOS_COM_QUEBRA = {"paragraph", "heading", "listItem", "codeBlock"}

RE_CENARIO = re.compile(
    r"^(?:#{1,3}\s*)?(?:(?:AC|CA|TC|CT)\s*[-–]?\s*\d+\s*[-–:]\s*)?"
    r"(?:Scenario|Cen[aá]rio)\s*:\s*(.+)$",
    re.IGNORECASE | re.MULTILINE,
)


def extrair_texto_adf(node: Any) -> str:
    """Extrai texto plano de um nó ADF (Atlassian Document Format) da API v3 do Jira."""
    if isinstance(node, str):
        return node

    out: list[str] = []
    if isinstance(node, dict):
        texto = node.get("text")
        if isinstance(texto, str):
            out.append(texto)

        content = node.get("content")
        if isinstance(content, list):
            for child in content:
                out.append(extrair_texto_adf(child))

        node_type = node.get("type")
        if isinstance(node_type, str) and node_type in _TIPOS_COM_QUEBRA:
            out.append("\n")

    return "".join(out)


def _linhas(texto: str) -> list[str]:
    """Equivalente ao `str::lines()` do Rust: quebra só em \\n e descarta o \\r final."""
    return [linha.rstrip("\r") for linha in texto.split("\n")]


def _normalizar_gherkin(linha: str, keyword_en: str) -> str:
    """Troca a palavra-chave original (PT ou EN) pela padronizada em inglês."""
    partes = re.split(r"\s", linha, maxsplit=1)
    resto = partes[1].strip() if len(partes) > 1 else ""
    return f"{keyword_en} {resto}"


def _remover_keyword(linha: str) -> str:
    partes = re.split(r"\s", linha, maxsplit=1)
    return partes[1].strip() if len(partes) > 1 else ""


def _limpar_que(s: str) -> str:
    return s[len("que "):] if s.startswith("que ") else s


def _limpar_sistema_deve(s: str) -> str:
    prefixo = "o sistema deve "
    return s[len(prefixo):] if s.startswith(prefixo) else s


def _capitalizar_primeira(s: str) -> str:
    if not s:
        return ""
    return f"{s[0].upper()}{s[1:].rstrip('.')}."


def parsear_cenarios(texto: str, is_tc: bool) -> list[CenarioQase]:
    """Quebra o texto em cenários e normaliza cada bloco Gherkin."""
    prefixo = "TC" if is_tc else "AC"

    indices: list[tuple[int, str]] = []
    for m in RE_CENARIO.finditer(texto):
        titulo_limpo = m.group(1).strip().strip('"')
        indices.append((m.start(), titulo_limpo))

    cenarios: list[CenarioQase] = []

    for i, (start, titulo) in enumerate(indices):
        end = indices[i + 1][0] if i + 1 < len(indices) else len(texto)
        bloco = texto[start:end]
        cenario_id = f"{prefixo}{i + 1:02d}"

        related_ac: Optional[str] = None
        pre_expl: list[str] = []
        post_expl: list[str] = []
        parameters: list[str] = []

        givens: list[str] = []
        thens: list[str] = []
        gherkin_lines: list[str] = []

        secao_atual = ""
        ultimo_bloco_gherkin = ""

        for linha in _linhas(bloco)[1:]:  # pula a própria linha do "Scenario:"
            l = linha.strip()
            if not l or l.startswith("```") or l.startswith("{code"):
                continue

            lower = l.lower()

            # --- Cabeçalhos de seção -------------------------------------
            if lower.startswith("### related ac") or lower.startswith("related ac:"):
                secao_atual = "related_ac"
                if ":" in l:
                    valor = l.split(":", 1)[1].strip()
                    if valor:
                        related_ac = valor
                continue
            if lower.startswith("### pre-conditions") or lower.startswith("pre-conditions:"):
                secao_atual = "pre"
                continue
            if lower.startswith("### post-conditions") or lower.startswith("post-conditions:"):
                secao_atual = "post"
                continue
            if lower.startswith("### parameters") or lower.startswith("parameters:"):
                secao_atual = "params"
                continue
            if lower.startswith("### gherkin") or lower.startswith("gherkin:"):
                secao_atual = "gherkin"
                continue

            # --- Linhas Gherkin ------------------------------------------
            if lower.startswith("given ") or lower.startswith("dado "):
                secao_atual = "gherkin"
                ultimo_bloco_gherkin = "given"
                norm = _normalizar_gherkin(l, "Given")
                givens.append(_remover_keyword(norm))
                gherkin_lines.append(norm)
                continue
            if lower.startswith("when ") or lower.startswith("quando "):
                secao_atual = "gherkin"
                ultimo_bloco_gherkin = "when"
                gherkin_lines.append(_normalizar_gherkin(l, "When"))
                continue
            if (
                lower.startswith("then ")
                or lower.startswith("então ")
                or lower.startswith("entao ")
            ):
                secao_atual = "gherkin"
                ultimo_bloco_gherkin = "then"
                norm = _normalizar_gherkin(l, "Then")
                thens.append(_remover_keyword(norm))
                gherkin_lines.append(norm)
                continue
            if (
                lower.startswith("and ") or lower.startswith("e ") or lower.startswith("mas ")
            ) and secao_atual == "gherkin":
                norm = _normalizar_gherkin(l, "And")
                conteudo = _remover_keyword(norm)
                if ultimo_bloco_gherkin == "given":
                    givens.append(conteudo)
                elif ultimo_bloco_gherkin == "then":
                    thens.append(conteudo)
                gherkin_lines.append(norm)
                continue

            # --- Itens soltos dentro da seção corrente --------------------
            item_limpo = l.lstrip("-").lstrip("*").strip()
            if secao_atual == "related_ac":
                if related_ac is None and item_limpo:
                    related_ac = item_limpo
            elif secao_atual == "pre":
                if item_limpo:
                    pre_expl.append(item_limpo)
            elif secao_atual == "post":
                if item_limpo:
                    post_expl.append(item_limpo)
            elif secao_atual == "params":
                if item_limpo:
                    parameters.append(item_limpo)

        pre_conditions = pre_expl or [
            _capitalizar_primeira(_limpar_que(g)) for g in givens
        ]
        post_conditions = post_expl or [
            _capitalizar_primeira(_limpar_sistema_deve(t)) for t in thens
        ]

        cenarios.append(
            CenarioQase(
                id=cenario_id,
                titulo=titulo,
                related_ac=related_ac,
                pre_conditions=pre_conditions,
                post_conditions=post_conditions,
                parameters=parameters,
                gherkin="\n".join(gherkin_lines),
            )
        )

    return cenarios
