"""Estruturas de dados do documento Qase (equivalente a src/model.rs)."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Optional


@dataclass
class CenarioQase:
    id: str                                  # Ex: "AC01" ou "TC01"
    titulo: str                              # Ex: "Garantir unicidade do e-mail"
    related_ac: Optional[str] = None         # Ex: "AC01" nos TCs
    pre_conditions: list[str] = field(default_factory=list)
    post_conditions: list[str] = field(default_factory=list)
    parameters: list[str] = field(default_factory=list)  # Ex: ["Email: registered"]
    gherkin: str = ""


@dataclass
class DocumentoQase:
    jira_issue: str
    epic: str
    us_title: str
    us_numero: str
    epic_numero: str
    criterios_aceite: list[CenarioQase] = field(default_factory=list)
    casos_teste: list[CenarioQase] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serializa para o contexto do template (equivalente ao serde::Serialize)."""
        return asdict(self)


@dataclass
class IssueResumo:
    key: str
    summary: str

    def __str__(self) -> str:
        return f"[{self.key}] {self.summary}"
