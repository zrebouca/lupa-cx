"""
Auditoria de uma conversa: junta a avaliação da IA com as métricas do código
e aplica as checagens de qualidade da própria IA.

Fluxo de uma conversa:
    conversa -> IA avalia critérios de texto -> código calcula o tempo
             -> código confere se cada evidência existe mesmo na conversa
             -> código calcula a nota geral ponderada (0 a 100)
"""

import re
import unicodedata

from .avaliador import ErroDoAvaliador
from .criterios import Configuracao
from .metricas import avaliar_tempo
from .modelos import AtritoIA, AuditoriaIA, AvaliacaoFinal, Conversa, ResultadoConversa


# ------------------------------------------------------------------
# Checagem de evidência (anti-alucinação)
# ------------------------------------------------------------------
def _normalizar(texto: str) -> str:
    """Deixa o texto comparável: minúsculas, aspas retas, espaços simples."""
    texto = unicodedata.normalize("NFC", texto).lower()
    texto = texto.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    texto = re.sub(r"\s+", " ", texto)
    return texto.strip(" \"'")


def evidencia_confere(evidencia: str, conversa: Conversa) -> bool:
    """
    True se o trecho citado pela IA aparece na conversa.

    Se a IA usar reticências para pular um pedaço ("Oi... pedido"), cada parte
    precisa existir na conversa.
    """
    texto_da_conversa = _normalizar(" ".join(m.texto for m in conversa.mensagens))
    partes = re.split(r"\.\.\.|…|\[\.\.\.\]", evidencia)
    partes = [_normalizar(p) for p in partes]
    partes = [p for p in partes if len(p) >= 3]
    if not partes:
        return False
    return all(p in texto_da_conversa for p in partes)


# ------------------------------------------------------------------
# Nota geral
# ------------------------------------------------------------------
def nota_1a5_para_100(nota: float) -> float:
    """Converte nota de 1 a 5 em 0 a 100 (1 = 0, 3 = 50, 5 = 100)."""
    return (nota - 1) / 4 * 100


def calcular_nota_geral(avaliacoes: list[AvaliacaoFinal], config: Configuracao) -> float:
    """Média ponderada pelos pesos do YAML, convertida para 0 a 100."""
    soma_pesos = 0.0
    soma = 0.0
    for avaliacao in avaliacoes:
        peso = config.por_id(avaliacao.criterio_id).peso
        soma += avaliacao.nota * peso
        soma_pesos += peso
    if soma_pesos == 0:
        return 0.0
    return round(nota_1a5_para_100(soma / soma_pesos), 1)


# ------------------------------------------------------------------
# Auditoria completa de uma conversa
# ------------------------------------------------------------------
def montar_resultado(
    conversa: Conversa, auditoria_ia: AuditoriaIA, config: Configuracao
) -> ResultadoConversa:
    """Combina a resposta da IA com as métricas e checagens do código."""
    notas_da_ia = {a.criterio_id: a for a in auditoria_ia.avaliacoes}

    avaliacoes: list[AvaliacaoFinal] = []
    for criterio in config.criterios:
        if criterio.tipo == "metrica":
            avaliacoes.append(avaliar_tempo(conversa, criterio))
            continue

        da_ia = notas_da_ia.get(criterio.id)
        if da_ia is None:
            raise ErroDoAvaliador(
                f"A IA não avaliou o critério '{criterio.id}' na conversa {conversa.conversa_id}."
            )
        avaliacoes.append(
            AvaliacaoFinal(
                criterio_id=criterio.id,
                nota=min(5, max(1, da_ia.nota)),  # garante que fica entre 1 e 5
                justificativa=da_ia.justificativa,
                evidencia=da_ia.evidencia,
                evidencia_confere=evidencia_confere(da_ia.evidencia, conversa),
                origem="ia",
            )
        )

    # Categoria fora da lista do YAML vira "outro", para o ranking não se espalhar.
    atritos = [
        AtritoIA(
            categoria=a.categoria if a.categoria in config.categorias_de_atrito else "outro",
            descricao=a.descricao,
        )
        for a in auditoria_ia.pontos_de_atrito
    ]

    return ResultadoConversa(
        conversa_id=conversa.conversa_id,
        canal=conversa.canal,
        atendente=conversa.atendente,
        nota_geral=calcular_nota_geral(avaliacoes, config),
        avaliacoes=avaliacoes,
        pontos_de_atrito=atritos,
        resposta_sugerida=auditoria_ia.resposta_sugerida,
        resumo=auditoria_ia.resumo,
    )


def auditar_conversa(conversa: Conversa, avaliador, config: Configuracao) -> ResultadoConversa:
    auditoria_ia = avaliador.avaliar_conversa(conversa)
    return montar_resultado(conversa, auditoria_ia, config)
