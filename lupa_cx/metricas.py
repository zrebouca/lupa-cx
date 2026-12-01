"""
Métricas calculadas pelo código (sem IA).

Por que não deixar a IA avaliar o tempo? Porque tempo é um número objetivo:
dá para calcular com exatidão a partir dos horários. IA é boa para julgar
texto (empatia, clareza); código é melhor para contar e medir.
"""

import math

from .criterios import Criterio
from .modelos import AvaliacaoFinal, Conversa


def minutos_ate_primeira_resposta(conversa: Conversa) -> float | None:
    """Minutos entre a primeira mensagem do cliente e a primeira do atendente."""
    primeira_do_cliente = next((m for m in conversa.mensagens if m.autor == "cliente"), None)
    if primeira_do_cliente is None:
        return None

    primeira_do_atendente = next(
        (
            m
            for m in conversa.mensagens
            if m.autor == "atendente" and m.data_hora >= primeira_do_cliente.data_hora
        ),
        None,
    )
    if primeira_do_atendente is None:
        return None

    diferenca = primeira_do_atendente.data_hora - primeira_do_cliente.data_hora
    return diferenca.total_seconds() / 60


def nota_de_tempo(minutos: float | None, meta: float) -> int:
    """
    Converte o tempo de primeira resposta em nota de 1 a 5.

    - Dentro da meta: nota 5.
    - Cada "meta" a mais (ou fração) tira 1 ponto. Ex.: meta de 2 min
      -> 3 min = nota 4, 5 min = nota 3, 7 min = nota 2, 9 min ou mais = nota 1.
    - Sem resposta do atendente: nota 1.
    """
    if minutos is None:
        return 1
    if minutos <= meta:
        return 5
    faixas_acima = math.ceil((minutos - meta) / meta)
    return max(1, 5 - faixas_acima)


def _formatar_minutos(minutos: float) -> str:
    if minutos < 60:
        return f"{minutos:.1f} min".replace(".0 min", " min")
    horas = minutos / 60
    return f"{horas:.1f} h".replace(".0 h", " h")


def avaliar_tempo(conversa: Conversa, criterio: Criterio) -> AvaliacaoFinal:
    """Gera a avaliação do critério de tempo no mesmo formato das avaliações da IA."""
    meta = criterio.metas_minutos.get(conversa.canal)
    if meta is None:
        # Canal sem meta definida: usa a maior meta do YAML (mais tolerante).
        meta = max(criterio.metas_minutos.values())

    minutos = minutos_ate_primeira_resposta(conversa)
    nota = nota_de_tempo(minutos, meta)

    if minutos is None:
        justificativa = "O atendente não respondeu o cliente nesta conversa."
        evidencia = "Sem resposta do atendente."
    else:
        justificativa = (
            f"Primeira resposta em {_formatar_minutos(minutos)} "
            f"(meta do canal {conversa.canal}: {_formatar_minutos(meta)})."
        )
        evidencia = f"Calculado pelos horários das mensagens: {_formatar_minutos(minutos)}."

    return AvaliacaoFinal(
        criterio_id=criterio.id,
        nota=nota,
        justificativa=justificativa,
        evidencia=evidencia,
        evidencia_confere=True,  # é um cálculo, não uma citação
        origem="metrica",
    )
