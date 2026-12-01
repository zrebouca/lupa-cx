"""
Ponto de entrada do Lupa CX.

Exemplos:
    python -m lupa_cx --demo
    python -m lupa_cx --entrada dados/conversas_exemplo.csv
    python -m lupa_cx --entrada dados/txt --saida saida/txt
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from .analise import resumo_geral, resumo_por_atendente
from .auditoria import auditar_conversa
from .avaliador import (
    AvaliadorDemo,
    ErroDoAvaliador,
    criar_avaliador,
    montar_resumo_para_coaching,
)
from .conversas import ErroDeEntrada, carregar_entrada
from .criterios import ErroDeConfiguracao, carregar_criterios
from .relatorio import gerar_relatorio_html

# Pasta com os arquivos que acompanham o programa (critérios, dados, templates).
# No .exe, o PyInstaller extrai esses arquivos numa pasta temporária, e
# Path(__file__) já aponta para lá, então o mesmo código funciona nos dois casos.
PASTA_DO_PROJETO = Path(__file__).resolve().parent.parent

# Pasta "do usuário": onde ficam o .env, a pasta saida e os critérios editáveis.
# Rodando pelo Python é a pasta do projeto; no .exe é a pasta onde o .exe está.
if getattr(sys, "frozen", False):
    PASTA_DO_USUARIO = Path(sys.executable).resolve().parent
else:
    PASTA_DO_USUARIO = PASTA_DO_PROJETO


def _preferir_copia_do_usuario(relativo: str) -> Path:
    """Usa o arquivo ao lado do .exe se existir (editável); senão, o embutido."""
    copia = PASTA_DO_USUARIO / relativo
    return copia if copia.exists() else PASTA_DO_PROJETO / relativo


ENTRADA_DEMO = _preferir_copia_do_usuario("dados/conversas_exemplo.csv")
RESULTADOS_DEMO = PASTA_DO_PROJETO / "exemplos" / "resultados_demo.json"
CRITERIOS_PADRAO = _preferir_copia_do_usuario("config/criterios.yaml")
ARQUIVO_ENV = PASTA_DO_USUARIO / ".env"


def executar(entrada, criterios, saida, avaliador, log=print) -> Path:
    """
    Roda o fluxo completo e devolve o caminho do relatório HTML.

    `log` é a função que mostra o progresso: print no terminal,
    ou a caixa de texto quando roda pela janela.
    """
    config = carregar_criterios(criterios)
    conversas = carregar_entrada(entrada)
    log(f"{len(conversas)} conversa(s) carregada(s). Avaliando com: {avaliador.modelo}")

    # 1) Audita cada conversa. Se uma falhar, as outras continuam.
    resultados, falhas = [], []
    for i, conversa in enumerate(conversas, start=1):
        prefixo = f"  [{i}/{len(conversas)}] {conversa.conversa_id} ({conversa.atendente})..."
        try:
            resultado = auditar_conversa(conversa, avaliador, config)
            resultados.append(resultado)
            log(f"{prefixo} nota {resultado.nota_geral:.0f}")
        except ErroDoAvaliador as erro:
            falhas.append({"conversa_id": conversa.conversa_id, "erro": str(erro)})
            log(f"{prefixo} FALHOU: {erro}")

    if not resultados:
        raise ErroDoAvaliador("Nenhuma conversa pôde ser avaliada.")

    # 2) Junta os números (por atendente e geral).
    por_atendente = resumo_por_atendente(resultados, config)
    geral = resumo_geral(resultados, config)

    # 3) Gera um plano de coaching GROW para cada atendente.
    coaching = {}
    for atendente, dados in por_atendente.items():
        try:
            resumo = montar_resumo_para_coaching(atendente, dados)
            coaching[atendente] = avaliador.gerar_coaching(atendente, resumo)
            log(f"  Plano de coaching: {atendente}... ok")
        except ErroDoAvaliador as erro:
            log(f"  Plano de coaching: {atendente}... FALHOU: {erro}")

    # 4) Salva o JSON (para outras ferramentas) e o HTML (para pessoas).
    saida = Path(saida)
    saida.mkdir(parents=True, exist_ok=True)
    gerado_em = datetime.now().strftime("%d/%m/%Y %H:%M")

    dados_json = {
        "gerado_em": gerado_em,
        "modelo": avaliador.modelo,
        "resumo_geral": geral,
        "por_atendente": por_atendente,
        "conversas": [r.model_dump() for r in resultados],
        "coaching": {a: p.model_dump() for a, p in coaching.items()},
        "falhas": falhas,
    }
    (saida / "resultado.json").write_text(
        json.dumps(dados_json, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    caminho_html = saida / "relatorio.html"
    html = gerar_relatorio_html(
        config=config,
        conversas={c.conversa_id: c for c in conversas},
        resultados=resultados,
        geral=geral,
        por_atendente=por_atendente,
        coaching=coaching,
        falhas=falhas,
        modelo=avaliador.modelo,
        gerado_em=gerado_em,
    )
    caminho_html.write_text(html, encoding="utf-8")
    return caminho_html


def main(argv=None) -> int:
    # Garante acentos corretos no terminal do Windows.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(
        prog="lupa_cx",
        description="Audita conversas de atendimento com IA e gera relatório de qualidade.",
    )
    parser.add_argument("--entrada", help="Arquivo .csv/.txt ou pasta com as conversas.")
    parser.add_argument("--criterios", default=str(CRITERIOS_PADRAO), help="YAML de critérios.")
    parser.add_argument("--saida", default="saida", help="Pasta onde salvar o relatório.")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Usa resultados de exemplo já prontos (não precisa de chave de API).",
    )
    parser.add_argument(
        "--provedor",
        choices=["gemini", "claude"],
        help="IA usada na auditoria. Padrão: LUPA_PROVEDOR do .env, ou gemini (gratuito).",
    )
    args = parser.parse_args(argv)

    load_dotenv(ARQUIVO_ENV)

    try:
        if args.demo:
            entrada = args.entrada or ENTRADA_DEMO
            avaliador = AvaliadorDemo(RESULTADOS_DEMO)
        else:
            if not args.entrada:
                parser.error("informe --entrada (ou use --demo para ver um exemplo).")
            entrada = args.entrada
            avaliador = criar_avaliador(carregar_criterios(args.criterios), args.provedor)

        caminho = executar(entrada, args.criterios, args.saida, avaliador)
    except (ErroDeEntrada, ErroDeConfiguracao, ErroDoAvaliador) as erro:
        print(f"\nErro: {erro}")
        return 1

    print(f"\nPronto! Abra o relatório: {caminho.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
