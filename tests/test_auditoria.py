"""Testes das regras de negócio: tempo, evidência, nota geral, ofensores e Claude (simulado)."""

import json
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from lupa_cx.__main__ import executar
from lupa_cx.analise import ranking_de_ofensores, taxa_de_resolucao
from lupa_cx.auditoria import calcular_nota_geral, evidencia_confere, montar_resultado
from lupa_cx.avaliador import (
    AvaliadorClaude,
    AvaliadorDemo,
    AvaliadorGemini,
    ErroDoAvaliador,
    criar_avaliador,
)
from lupa_cx.conversas import carregar_csv
from lupa_cx.criterios import carregar_criterios
from lupa_cx.metricas import minutos_ate_primeira_resposta, nota_de_tempo
from lupa_cx.modelos import AuditoriaIA, AvaliacaoFinal, Conversa, Mensagem

RAIZ = Path(__file__).resolve().parent.parent
CONFIG = carregar_criterios(RAIZ / "config" / "criterios.yaml")
CONVERSAS = {c.conversa_id: c for c in carregar_csv(RAIZ / "dados" / "conversas_exemplo.csv")}
DEMO = json.loads((RAIZ / "exemplos" / "resultados_demo.json").read_text(encoding="utf-8"))


# ---------------- Tempo (métrica) ----------------
@pytest.mark.parametrize(
    "minutos, esperado",
    [(1, 5), (2, 5), (3, 4), (4, 4), (5, 3), (7, 2), (9, 1), (60, 1), (None, 1)],
)
def test_nota_de_tempo_no_chat(minutos, esperado):
    assert nota_de_tempo(minutos, meta=2) == esperado


def test_minutos_ate_primeira_resposta():
    # C003: cliente às 08:00, atendente às 14:30 -> 390 minutos
    assert minutos_ate_primeira_resposta(CONVERSAS["C003"]) == 390


def test_conversa_sem_resposta_do_atendente():
    conversa = Conversa(
        conversa_id="X",
        canal="chat",
        atendente="Ana",
        mensagens=[Mensagem(data_hora=datetime(2026, 1, 1, 10), autor="cliente", texto="oi?")],
    )
    assert minutos_ate_primeira_resposta(conversa) is None


# ---------------- Evidência (anti-alucinação) ----------------
def test_evidencia_literal_confere():
    assert evidencia_confere("Favor aguardar.", CONVERSAS["C006"])


def test_evidencia_ignora_maiusculas_e_espacos():
    assert evidencia_confere("  favor   AGUARDAR ", CONVERSAS["C006"])


def test_evidencia_inventada_nao_confere():
    assert not evidencia_confere("Vou resolver seu reembolso agora mesmo", CONVERSAS["C006"])


def test_evidencia_com_reticencias_confere_cada_parte():
    assert evidencia_confere("Prezado cliente... Favor aguardar.", CONVERSAS["C006"])


# ---------------- Nota geral e análise ----------------
def _avaliacao(criterio_id, nota):
    return AvaliacaoFinal(
        criterio_id=criterio_id, nota=nota, justificativa="", evidencia="",
        evidencia_confere=True, origem="ia",
    )


def test_nota_geral_todas_5_e_100_e_todas_1_e_0():
    assert calcular_nota_geral([_avaliacao(c.id, 5) for c in CONFIG.criterios], CONFIG) == 100
    assert calcular_nota_geral([_avaliacao(c.id, 1) for c in CONFIG.criterios], CONFIG) == 0


def test_nota_geral_respeita_os_pesos():
    # resolucao tem peso 3 e tom peso 1: média ponderada = (5*3 + 1*1) / 4 = 4 -> 75
    nota = calcular_nota_geral([_avaliacao("resolucao", 5), _avaliacao("tom", 1)], CONFIG)
    assert nota == 75


def test_resultado_marca_evidencia_inventada_e_normaliza_categoria():
    auditoria = AuditoriaIA.model_validate(DEMO["auditorias"]["C007"])
    auditoria.pontos_de_atrito[0].categoria = "categoria que não existe"
    resultado = montar_resultado(CONVERSAS["C007"], auditoria, CONFIG)

    tom = next(a for a in resultado.avaliacoes if a.criterio_id == "tom")
    assert tom.evidencia_confere is False  # o demo tem uma evidência parafraseada de propósito
    assert resultado.pontos_de_atrito[0].categoria == "outro"
    tempo = next(a for a in resultado.avaliacoes if a.criterio_id == "tempo")
    assert tempo.origem == "metrica" and tempo.nota == 4  # 3 min com meta de 2 min


def test_ia_sem_um_criterio_gera_erro():
    dados = json.loads(json.dumps(DEMO["auditorias"]["C001"]))
    dados["avaliacoes"] = [a for a in dados["avaliacoes"] if a["criterio_id"] != "clareza"]
    with pytest.raises(ErroDoAvaliador, match="clareza"):
        montar_resultado(CONVERSAS["C001"], AuditoriaIA.model_validate(dados), CONFIG)


def test_ranking_e_taxa_de_resolucao_do_demo():
    avaliador = AvaliadorDemo(RAIZ / "exemplos" / "resultados_demo.json")
    resultados = [
        montar_resultado(c, avaliador.avaliar_conversa(c), CONFIG) for c in CONVERSAS.values()
    ]
    ofensores = ranking_de_ofensores(resultados)
    assert ofensores[0]["categoria"] == "sem prazo ou próximo passo"
    assert ofensores[0]["ocorrencias"] == 5
    assert taxa_de_resolucao(resultados) == pytest.approx(58.3)


# ---------------- Fluxo completo (modo demo) ----------------
def test_modo_demo_gera_html_e_json(tmp_path):
    avaliador = AvaliadorDemo(RAIZ / "exemplos" / "resultados_demo.json")
    html = executar(
        RAIZ / "dados" / "conversas_exemplo.csv", RAIZ / "config" / "criterios.yaml",
        tmp_path, avaliador,
    )
    texto = html.read_text(encoding="utf-8")
    assert "Relatório de qualidade do atendimento" in texto
    assert "W · Próximos passos" in texto
    dados = json.loads((tmp_path / "resultado.json").read_text(encoding="utf-8"))
    assert dados["resumo_geral"]["conversas"] == 12
    assert set(dados["coaching"]) == {"Bruna", "Caio", "Diego", "Elisa"}


# ---------------- Claude (com cliente falso, sem internet) ----------------
class ClienteFalso:
    """Imita client.beta.messages.parse e guarda os argumentos recebidos."""

    def __init__(self, resposta_pronta):
        self.chamadas = []
        resposta = SimpleNamespace(stop_reason="end_turn", parsed_output=resposta_pronta)
        self.beta = SimpleNamespace(
            messages=SimpleNamespace(parse=lambda **kw: self.chamadas.append(kw) or resposta)
        )


def test_avaliador_claude_monta_a_chamada_certa():
    pronta = AuditoriaIA.model_validate(DEMO["auditorias"]["C001"])
    cliente = ClienteFalso(pronta)
    avaliador = AvaliadorClaude(CONFIG, modelo="claude-opus-5-5", cliente=cliente)

    resultado = avaliador.avaliar_conversa(CONVERSAS["C001"])

    assert resultado == pronta
    chamada = cliente.chamadas[0]
    assert chamada["model"] == "claude-opus-5-5"
    assert chamada["output_format"] is AuditoriaIA
    assert "empatia" in chamada["system"] and "Moda Brisa" in chamada["system"]
    assert "pedido 48213" in chamada["messages"][0]["content"]


class GeminiFalso:
    """Imita client.models.generate_content do Gemini."""

    def __init__(self, resposta_pronta, erros_antes=0):
        self.chamadas = []
        self.erros_antes = erros_antes
        self.resposta = SimpleNamespace(parsed=resposta_pronta)
        self.models = SimpleNamespace(generate_content=self._gerar)

    def _gerar(self, **kw):
        from google.genai import errors

        self.chamadas.append(kw)
        if self.erros_antes > 0:
            self.erros_antes -= 1
            raise errors.ClientError(429, {"error": {"message": "limite", "status": "RESOURCE_EXHAUSTED"}})
        return self.resposta


def test_avaliador_gemini_monta_a_chamada_certa():
    pronta = AuditoriaIA.model_validate(DEMO["auditorias"]["C001"])
    cliente = GeminiFalso(pronta)
    avaliador = AvaliadorGemini(CONFIG, modelo="gemini-flash-latest", cliente=cliente)

    assert avaliador.avaliar_conversa(CONVERSAS["C001"]) == pronta
    chamada = cliente.chamadas[0]
    assert chamada["model"] == "gemini-flash-latest"
    assert chamada["config"].response_schema is AuditoriaIA
    assert "Moda Brisa" in chamada["config"].system_instruction
    assert "pedido 48213" in chamada["contents"]


def test_avaliador_gemini_espera_e_tenta_de_novo_no_limite_gratuito(monkeypatch):
    monkeypatch.setattr("lupa_cx.avaliador.time.sleep", lambda s: None)  # não esperar de verdade
    pronta = AuditoriaIA.model_validate(DEMO["auditorias"]["C001"])
    cliente = GeminiFalso(pronta, erros_antes=2)
    avisos = []
    avaliador = AvaliadorGemini(CONFIG, cliente=cliente, log=avisos.append)

    assert avaliador.avaliar_conversa(CONVERSAS["C001"]) == pronta
    assert len(cliente.chamadas) == 3
    assert len(avisos) == 2


def test_gemini_e_o_provedor_padrao_e_pede_chave(monkeypatch):
    monkeypatch.delenv("LUPA_PROVEDOR", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(ErroDoAvaliador, match="aistudio.google.com"):
        criar_avaliador(CONFIG)
    with pytest.raises(ErroDoAvaliador, match="desconhecido"):
        criar_avaliador(CONFIG, "chatgpt")


def test_avaliador_claude_trata_recusa():
    cliente = ClienteFalso(None)
    cliente.beta.messages.parse = lambda **kw: SimpleNamespace(stop_reason="refusal", parsed_output=None)
    avaliador = AvaliadorClaude(CONFIG, cliente=cliente)
    with pytest.raises(ErroDoAvaliador, match="recusou"):
        avaliador.avaliar_conversa(CONVERSAS["C001"])
