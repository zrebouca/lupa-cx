"""Testes da leitura de conversas (CSV/TXT) e do YAML de critérios."""

from pathlib import Path

import pytest

from lupa_cx.conversas import ErroDeEntrada, carregar_csv, carregar_entrada, carregar_txt
from lupa_cx.criterios import ErroDeConfiguracao, carregar_criterios

RAIZ = Path(__file__).resolve().parent.parent


def test_csv_de_exemplo_agrupa_mensagens_por_conversa():
    conversas = carregar_csv(RAIZ / "dados" / "conversas_exemplo.csv")
    assert len(conversas) == 12
    c001 = next(c for c in conversas if c.conversa_id == "C001")
    assert c001.atendente == "Bruna"
    assert c001.canal == "chat"
    assert len(c001.mensagens) == 6
    assert c001.mensagens[0].autor == "cliente"


def test_mensagens_ficam_em_ordem_cronologica(tmp_path):
    arquivo = tmp_path / "fora_de_ordem.csv"
    arquivo.write_text(
        "conversa_id,canal,atendente,data_hora,autor,mensagem\n"
        "X1,chat,Ana,2026-01-01 10:05,atendente,segunda\n"
        "X1,chat,Ana,2026-01-01 10:00,cliente,primeira\n",
        encoding="utf-8",
    )
    conversa = carregar_csv(arquivo)[0]
    assert [m.texto for m in conversa.mensagens] == ["primeira", "segunda"]


def test_csv_sem_coluna_obrigatoria_da_erro_amigavel(tmp_path):
    arquivo = tmp_path / "ruim.csv"
    arquivo.write_text("conversa_id,canal,mensagem\nX1,chat,oi\n", encoding="utf-8")
    with pytest.raises(ErroDeEntrada, match="faltam as colunas"):
        carregar_csv(arquivo)


def test_txt_de_exemplo_le_cabecalho_e_mensagens():
    conversa = carregar_txt(RAIZ / "dados" / "txt" / "C013.txt")
    assert conversa.conversa_id == "C013"
    assert conversa.atendente == "Bruna"
    assert len(conversa.mensagens) == 5
    assert conversa.mensagens[1].autor == "atendente"


def test_pasta_com_ids_repetidos_e_recusada(tmp_path):
    conteudo = (
        "conversa_id,canal,atendente,data_hora,autor,mensagem\n"
        "X1,chat,Ana,2026-01-01 10:00,cliente,oi\n"
    )
    (tmp_path / "a.csv").write_text(conteudo, encoding="utf-8")
    (tmp_path / "b.csv").write_text(conteudo, encoding="utf-8")
    with pytest.raises(ErroDeEntrada, match="repetido"):
        carregar_entrada(tmp_path)


def test_yaml_padrao_carrega_criterios_e_categorias():
    config = carregar_criterios(RAIZ / "config" / "criterios.yaml")
    ids = [c.id for c in config.criterios]
    assert ids == ["empatia", "clareza", "resolucao", "procedimento", "tom", "tempo"]
    assert [c.id for c in config.criterios_ia] == ids[:-1]  # tempo é métrica
    assert "outro" in config.categorias_de_atrito


def test_yaml_com_tipo_invalido_e_recusado(tmp_path):
    arquivo = tmp_path / "criterios.yaml"
    arquivo.write_text(
        "criterios:\n  - {id: x, nome: X, peso: 1, tipo: magia, descricao: teste}\n",
        encoding="utf-8",
    )
    with pytest.raises(ErroDeConfiguracao, match="tipo deve ser"):
        carregar_criterios(arquivo)
