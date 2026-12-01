"""
Análise do conjunto: notas por atendente, por critério e principais ofensores.

Tudo aqui é cálculo simples (médias e contagens). Nada de IA.
"""

from collections import Counter, defaultdict
from statistics import mean

from .auditoria import nota_1a5_para_100
from .criterios import Configuracao
from .modelos import ResultadoConversa

# Nota mínima no critério "resolucao" para contar como resolvido no 1º contato.
NOTA_MINIMA_FCR = 4


def media_por_criterio(resultados: list[ResultadoConversa]) -> dict[str, float]:
    """Média (1 a 5) de cada critério, considerando as conversas recebidas."""
    notas: dict[str, list[int]] = defaultdict(list)
    for r in resultados:
        for a in r.avaliacoes:
            notas[a.criterio_id].append(a.nota)
    return {criterio: round(mean(valores), 2) for criterio, valores in notas.items()}


def taxa_de_resolucao(resultados: list[ResultadoConversa]) -> float | None:
    """% de conversas com nota >= 4 em 'resolucao' (None se o critério não existir)."""
    notas = [
        a.nota for r in resultados for a in r.avaliacoes if a.criterio_id == "resolucao"
    ]
    if not notas:
        return None
    return round(100 * sum(1 for n in notas if n >= NOTA_MINIMA_FCR) / len(notas), 1)


def taxa_de_evidencias_conferidas(resultados: list[ResultadoConversa]) -> float:
    """% de evidências da IA que foram encontradas na conversa."""
    da_ia = [a for r in resultados for a in r.avaliacoes if a.origem == "ia"]
    if not da_ia:
        return 100.0
    return round(100 * sum(1 for a in da_ia if a.evidencia_confere) / len(da_ia), 1)


def ranking_de_ofensores(resultados: list[ResultadoConversa]) -> list[dict]:
    """Categorias de atrito mais frequentes, com as conversas onde apareceram."""
    contagem: Counter = Counter()
    onde: dict[str, list[str]] = defaultdict(list)
    for r in resultados:
        for atrito in r.pontos_de_atrito:
            contagem[atrito.categoria] += 1
            if r.conversa_id not in onde[atrito.categoria]:
                onde[atrito.categoria].append(r.conversa_id)

    return [
        {"categoria": categoria, "ocorrencias": total, "conversas": onde[categoria]}
        for categoria, total in contagem.most_common()
    ]


def resumo_por_atendente(
    resultados: list[ResultadoConversa], config: Configuracao
) -> dict[str, dict]:
    """Números de cada atendente, já no formato usado pelo relatório e pelo coaching."""
    por_atendente: dict[str, list[ResultadoConversa]] = defaultdict(list)
    for r in resultados:
        por_atendente[r.atendente].append(r)

    resumo = {}
    for atendente, lista in sorted(por_atendente.items()):
        medias = media_por_criterio(lista)
        # Critério mais fraco: menor média; no empate, o de maior peso (mais impacto).
        mais_fraco = min(medias, key=lambda cid: (medias[cid], -config.por_id(cid).peso))
        mais_forte = max(medias, key=lambda cid: (medias[cid], config.por_id(cid).peso))

        detalhes = []
        for r in lista:
            atritos = "; ".join(f"{a.categoria}: {a.descricao}" for a in r.pontos_de_atrito)
            detalhes.append(
                f"{r.conversa_id} (nota {r.nota_geral:.0f}): {r.resumo}"
                + (f" Atritos: {atritos}" if atritos else " Sem atritos.")
            )

        resumo[atendente] = {
            "conversas": len(lista),
            "nota_geral": round(mean(r.nota_geral for r in lista), 1),
            "medias": medias,
            "medias_por_nome": {config.por_id(cid).nome: m for cid, m in medias.items()},
            "criterio_mais_fraco": config.por_id(mais_fraco).nome,
            "criterio_mais_forte": config.por_id(mais_forte).nome,
            "taxa_resolucao": taxa_de_resolucao(lista),
            "detalhes": detalhes,
        }
    return resumo


def resumo_geral(resultados: list[ResultadoConversa], config: Configuracao) -> dict:
    medias = media_por_criterio(resultados)
    return {
        "conversas": len(resultados),
        "atendentes": len({r.atendente for r in resultados}),
        "nota_geral": round(mean(r.nota_geral for r in resultados), 1),
        "medias_por_criterio": medias,
        "medias_por_criterio_100": {c: round(nota_1a5_para_100(m), 1) for c, m in medias.items()},
        "taxa_resolucao": taxa_de_resolucao(resultados),
        "evidencias_conferidas": taxa_de_evidencias_conferidas(resultados),
        "ofensores": ranking_de_ofensores(resultados),
    }
