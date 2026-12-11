"""Integração com a REST API v3 do Jira e consultas JQL (equivalente a src/jira.rs)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

import requests

from .models import DocumentoQase, IssueResumo
from .parser import extrair_texto_adf, parsear_cenarios

TIMEOUT = 30


class JiraError(RuntimeError):
    """Erro de comunicação ou resposta inválida do Jira."""


@dataclass
class JiraConfig:
    base_url: str
    email: str
    api_token: str
    custom_field_ac: Optional[str] = None

    @property
    def url_limpa(self) -> str:
        return self.base_url.rstrip("/")

    @property
    def auth(self) -> tuple[str, str]:
        return (self.email, self.api_token)


def _get(cfg: JiraConfig, url: str, *, params: Optional[dict[str, Any]] = None,
         erro_conexao: str, erro_http: str) -> dict[str, Any]:
    try:
        resp = requests.get(
            url,
            auth=cfg.auth,
            params=params,
            headers={"Accept": "application/json"},
            timeout=TIMEOUT,
        )
    except requests.RequestException as exc:
        raise JiraError(f"{erro_conexao}: {exc}") from exc

    if not resp.ok:
        raise JiraError(f"{erro_http} (HTTP {resp.status_code})")

    try:
        return resp.json()
    except ValueError as exc:
        raise JiraError("O Jira respondeu com um corpo que não é JSON válido") from exc


def extrair_numero_chave(key: str) -> str:
    partes = key.split("-")
    return partes[1] if len(partes) > 1 else "0"


def separar_ac_e_tc(texto: str) -> tuple[str, str]:
    """Divide o texto no ponto em que começa a seção de Casos de Teste."""
    lower = texto.lower()
    pos_tc = -1
    for marcador in ("# test cases", "test cases", "casos de teste"):
        pos_tc = lower.find(marcador)
        if pos_tc != -1:
            break

    if pos_tc == -1:
        return texto, ""
    return texto[:pos_tc], texto[pos_tc:]


def buscar_e_montar_documento(cfg: JiraConfig, issue_key: str) -> DocumentoQase:
    url = f"{cfg.url_limpa}/rest/api/3/issue/{issue_key}"
    json_data = _get(
        cfg,
        url,
        erro_conexao="Falha ao conectar na API do Jira",
        erro_http="Jira retornou erro HTTP (verifique chave da issue e credenciais)",
    )

    fields: dict[str, Any] = json_data.get("fields") or {}

    summary = fields.get("summary")
    us_title = summary.strip() if isinstance(summary, str) else "História sem título"

    us_numero = extrair_numero_chave(issue_key)

    parent = fields.get("parent")
    if isinstance(parent, dict):
        key = parent.get("key") or ""
        epic_numero = extrair_numero_chave(key)

        parent_summary = (parent.get("fields") or {}).get("summary")
        epic_summary = (
            parent_summary.strip()
            if isinstance(parent_summary, str)
            else "Épico sem título"
        )

        if epic_summary.upper().startswith("EP"):
            epic_formatado = epic_summary
        else:
            epic_formatado = f"EP{epic_numero} - {epic_summary}"
    else:
        epic_numero = "0"
        epic_formatado = "EP0 - Sem Épico Vinculado"

    desc_texto = extrair_texto_adf(fields.get("description"))
    ac_field_texto = (
        extrair_texto_adf(fields.get(cfg.custom_field_ac))
        if cfg.custom_field_ac
        else ""
    )

    texto_completo = f"{desc_texto}\n{ac_field_texto}"
    bloco_ac, bloco_tc = separar_ac_e_tc(texto_completo)

    criterios_aceite = parsear_cenarios(bloco_ac, is_tc=False)
    casos_teste = parsear_cenarios(bloco_tc, is_tc=True)

    # Com um único AC, todo TC sem vínculo explícito aponta para ele.
    if len(criterios_aceite) == 1:
        unico_ac_id = criterios_aceite[0].id
        for tc in casos_teste:
            if tc.related_ac is None:
                tc.related_ac = unico_ac_id

    return DocumentoQase(
        jira_issue=issue_key.upper(),
        epic=epic_formatado,
        us_title=us_title,
        us_numero=us_numero,
        epic_numero=epic_numero,
        criterios_aceite=criterios_aceite,
        casos_teste=casos_teste,
    )


def buscar_por_jql(cfg: JiraConfig, jql: str) -> list[IssueResumo]:
    url = f"{cfg.url_limpa}/rest/api/3/search/jql"
    json_data = _get(
        cfg,
        url,
        params={"jql": jql, "fields": "summary", "maxResults": "100"},
        erro_conexao="Falha ao consultar JQL no Jira",
        erro_http="Erro HTTP na busca JQL do Jira",
    )

    lista: list[IssueResumo] = []
    for item in json_data.get("issues") or []:
        key = item.get("key") or ""
        summary = (item.get("fields") or {}).get("summary")
        summary = summary.strip() if isinstance(summary, str) else "Sem título"
        lista.append(IssueResumo(key=key, summary=summary))

    return lista


def listar_epicos_do_projeto(cfg: JiraConfig, project_key: str) -> list[IssueResumo]:
    jql = f"project = {project_key} AND issuetype = Epic ORDER BY created ASC"
    return buscar_por_jql(cfg, jql)


def listar_us_do_epico(cfg: JiraConfig, epic_key: str) -> list[IssueResumo]:
    jql = (
        f'(parent = {epic_key} OR "Epic Link" = {epic_key}) '
        'AND issuetype in (Story, "História") ORDER BY created ASC'
    )
    return buscar_por_jql(cfg, jql)
