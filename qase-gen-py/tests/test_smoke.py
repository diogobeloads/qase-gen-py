"""Teste de fumaça: mocka a API do Jira e valida parser + template ponta a ponta."""

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from qase_gen.cli import executar
from qase_gen.jira import separar_ac_e_tc
from qase_gen.parser import extrair_texto_adf, parsear_cenarios

DESCRICAO = """# Acceptance Criteria
AC 1: Scenario: Garantir unicidade do e-mail
Dado que o usuario informa um e-mail ja cadastrado
E que o formulario esta valido
Quando ele confirma o cadastro
Entao o sistema deve exibir mensagem de erro
### Parameters
- Email: registered, unregistered

# Test Cases
TC 1: Scenario: Cadastro com e-mail duplicado
### Related AC: AC01
Given o e-mail ja existe
When o usuario envia o formulario e confirma
Then o sistema deve bloquear o cadastro
"""

PAYLOAD_ISSUE = {
    "fields": {
        "summary": "Cadastro de usuario",
        "parent": {"key": "PROJ-10", "fields": {"summary": "Onboarding"}},
        "description": DESCRICAO,
    }
}


class RespostaFake:
    def __init__(self, payload):
        self._payload = payload
        self.ok = True
        self.status_code = 200

    def json(self):
        return self._payload


class TestParser(unittest.TestCase):
    def test_extrair_texto_adf(self):
        adf = {
            "type": "doc",
            "content": [
                {"type": "paragraph", "content": [{"type": "text", "text": "Ola"}]},
                {"type": "paragraph", "content": [{"type": "text", "text": "Mundo"}]},
            ],
        }
        self.assertEqual(extrair_texto_adf(adf), "Ola\nMundo\n")
        self.assertEqual(extrair_texto_adf("texto puro"), "texto puro")
        self.assertEqual(extrair_texto_adf(None), "")

    def test_separar_ac_e_tc(self):
        ac, tc = separar_ac_e_tc(DESCRICAO)
        self.assertIn("Garantir unicidade", ac)
        self.assertNotIn("Cadastro com e-mail duplicado", ac)
        self.assertIn("Cadastro com e-mail duplicado", tc)

    def test_cenarios_ac(self):
        ac_txt, _ = separar_ac_e_tc(DESCRICAO)
        cenarios = parsear_cenarios(ac_txt, is_tc=False)
        self.assertEqual(len(cenarios), 1)
        c = cenarios[0]
        self.assertEqual(c.id, "AC01")
        self.assertEqual(c.titulo, "Garantir unicidade do e-mail")
        # "Dado que ..." vira pre-condition sem o "que", capitalizado e com ponto
        self.assertEqual(
            c.pre_conditions,
            [
                "O usuario informa um e-mail ja cadastrado.",
                "O formulario esta valido.",
            ],
        )
        self.assertEqual(c.post_conditions, ["Exibir mensagem de erro."])
        self.assertEqual(c.parameters, ["Email: registered, unregistered"])
        # Palavras-chave PT normalizadas para EN
        self.assertEqual(
            c.gherkin.split("\n"),
            [
                "Given que o usuario informa um e-mail ja cadastrado",
                "And que o formulario esta valido",
                "When ele confirma o cadastro",
                "Then o sistema deve exibir mensagem de erro",
            ],
        )

    def test_cenarios_tc(self):
        _, tc_txt = separar_ac_e_tc(DESCRICAO)
        cenarios = parsear_cenarios(tc_txt, is_tc=True)
        self.assertEqual(len(cenarios), 1)
        self.assertEqual(cenarios[0].id, "TC01")
        self.assertEqual(cenarios[0].related_ac, "AC01")


class TestFluxoCompleto(unittest.TestCase):
    def test_gera_markdown(self):
        saida = Path("/tmp/saida_teste_qase")
        with mock.patch("qase_gen.jira.requests.get", return_value=RespostaFake(PAYLOAD_ISSUE)):
            codigo = executar([
                "PROJ-45",
                "--jira-url", "https://exemplo.atlassian.net",
                "--jira-email", "qa@exemplo.com",
                "--jira-token", "token-falso",
                "--out-dir", str(saida),
            ])
        self.assertEqual(codigo, 0)

        arquivo = saida / "PROJ-45.md"
        self.assertTrue(arquivo.exists())
        conteudo = arquivo.read_text(encoding="utf-8")

        self.assertIn("jira_issue: PROJ-45", conteudo)
        self.assertIn('epic: "EP10 - Onboarding"', conteudo)
        self.assertIn("## AC01 - Scenario: Garantir unicidade do e-mail", conteudo)
        self.assertIn("## TC01: Cadastro com e-mail duplicado", conteudo)
        self.assertIn("Checklist de Pendencias".replace("Pendencias", "Pend"), conteudo)
        # Acao composta no When deve virar pendencia
        self.assertIn("acao composta no 'When'".replace("acao", "ç"), conteudo.replace("ação", "ç"))
        print("\n----- MARKDOWN GERADO -----\n" + conteudo)


if __name__ == "__main__":
    unittest.main(verbosity=2)
