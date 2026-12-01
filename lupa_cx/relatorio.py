"""
Geração do relatório HTML.

O HTML é montado com Jinja2 a partir do arquivo templates/relatorio.html.
O relatório é um arquivo único, sem internet e sem bibliotecas externas:
dá para abrir no navegador ou mandar por e-mail.
"""

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .auditoria import nota_1a5_para_100

PASTA_TEMPLATES = Path(__file__).parent / "templates"


def classe_da_nota(nota: float) -> str:
    """Classe CSS da célula conforme a nota (1 a 5). Usada no mapa de calor."""
    if nota < 1.5:
        return "n1"
    if nota < 2.5:
        return "n2"
    if nota < 3.5:
        return "n3"
    if nota < 4.5:
        return "n4"
    return "n5"


def classe_da_nota_100(nota: float) -> str:
    """Mesma ideia, para notas de 0 a 100."""
    return classe_da_nota(1 + nota / 100 * 4)


def gerar_relatorio_html(
    config,
    conversas,
    resultados,
    geral,
    por_atendente,
    coaching,
    falhas,
    modelo,
    gerado_em,
) -> str:
    ambiente = Environment(
        loader=FileSystemLoader(PASTA_TEMPLATES),
        autoescape=select_autoescape(["html"]),  # protege contra HTML vindo dos dados
    )
    ambiente.filters["classe_nota"] = classe_da_nota
    ambiente.filters["classe_nota_100"] = classe_da_nota_100
    ambiente.filters["para_100"] = nota_1a5_para_100
    ambiente.filters["br"] = lambda n: f"{n:.1f}".replace(".", ",")
    ambiente.filters["inteiro"] = lambda n: f"{n:.0f}"

    template = ambiente.get_template("relatorio.html")
    maior_ofensor = max((o["ocorrencias"] for o in geral["ofensores"]), default=1)

    return template.render(
        empresa=config.empresa,
        criterios=config.criterios,
        conversas=conversas,
        resultados=resultados,
        geral=geral,
        por_atendente=por_atendente,
        coaching=coaching,
        falhas=falhas,
        modelo=modelo,
        gerado_em=gerado_em,
        maior_ofensor=maior_ofensor,
        nomes={c.id: c.nome for c in config.criterios},
    )
