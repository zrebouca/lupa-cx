"""
Leitura das conversas de atendimento.

Formatos aceitos:
1. CSV com uma linha por mensagem e as colunas:
   conversa_id, canal, atendente, data_hora, autor, mensagem
2. TXT com uma conversa por arquivo:
   # conversa: C013
   # canal: chat
   # atendente: Bruna
   [2026-11-08 14:00] Cliente: texto...
   [2026-11-08 14:01] Atendente: texto...
3. Uma pasta com vários arquivos .csv e/ou .txt.
"""

import csv
import re
from datetime import datetime
from pathlib import Path

from .modelos import Conversa, Mensagem

COLUNAS_CSV = ["conversa_id", "canal", "atendente", "data_hora", "autor", "mensagem"]

# Ex.: "[2026-11-08 14:00] Cliente: Oi, tudo bem?"
PADRAO_LINHA_TXT = re.compile(r"^\[(?P<data>[^\]]+)\]\s*(?P<autor>[^:]+):\s*(?P<texto>.*)$")


class ErroDeEntrada(Exception):
    """Erro com mensagem amigável quando o arquivo de entrada tem problema."""


def _ler_data(texto: str) -> datetime:
    """Aceita 'AAAA-MM-DD HH:MM' ou 'AAAA-MM-DD HH:MM:SS'."""
    for formato in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(texto.strip(), formato)
        except ValueError:
            continue
    raise ErroDeEntrada(f"Data/hora inválida: '{texto}'. Use AAAA-MM-DD HH:MM.")


def _normalizar_autor(autor: str) -> str:
    autor = autor.strip().lower()
    if autor not in ("cliente", "atendente"):
        raise ErroDeEntrada(f"Autor inválido: '{autor}'. Use 'cliente' ou 'atendente'.")
    return autor


def carregar_csv(caminho: Path) -> list[Conversa]:
    """Lê um CSV (uma linha por mensagem) e agrupa as mensagens por conversa."""
    conversas: dict[str, Conversa] = {}

    # utf-8-sig ignora o "BOM" que o Excel coloca no começo do arquivo.
    with open(caminho, encoding="utf-8-sig", newline="") as arquivo:
        leitor = csv.DictReader(arquivo)
        faltando = [c for c in COLUNAS_CSV if c not in (leitor.fieldnames or [])]
        if faltando:
            raise ErroDeEntrada(f"{caminho.name}: faltam as colunas {', '.join(faltando)}.")

        for numero, linha in enumerate(leitor, start=2):  # linha 1 é o cabeçalho
            cid = linha["conversa_id"].strip()
            if not cid:
                raise ErroDeEntrada(f"{caminho.name}, linha {numero}: conversa_id vazio.")

            if cid not in conversas:
                conversas[cid] = Conversa(
                    conversa_id=cid,
                    canal=linha["canal"].strip().lower(),
                    atendente=linha["atendente"].strip(),
                    mensagens=[],
                )

            conversas[cid].mensagens.append(
                Mensagem(
                    data_hora=_ler_data(linha["data_hora"]),
                    autor=_normalizar_autor(linha["autor"]),
                    texto=linha["mensagem"].strip(),
                )
            )

    # Garante a ordem cronológica das mensagens dentro de cada conversa.
    for conversa in conversas.values():
        conversa.mensagens.sort(key=lambda m: m.data_hora)
    return list(conversas.values())


def carregar_txt(caminho: Path) -> Conversa:
    """Lê uma conversa em TXT (cabeçalho com '# chave: valor' + mensagens)."""
    cabecalho: dict[str, str] = {}
    mensagens: list[Mensagem] = []

    for linha in caminho.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha:
            continue
        if linha.startswith("#"):
            # Só vira cabeçalho se tiver o formato "chave: valor"
            conteudo = linha.lstrip("#").strip()
            if ":" in conteudo:
                chave, valor = conteudo.split(":", 1)
                cabecalho[chave.strip().lower()] = valor.strip()
            continue

        encontrado = PADRAO_LINHA_TXT.match(linha)
        if encontrado:
            mensagens.append(
                Mensagem(
                    data_hora=_ler_data(encontrado["data"]),
                    autor=_normalizar_autor(encontrado["autor"]),
                    texto=encontrado["texto"].strip(),
                )
            )
        elif mensagens:
            # Linha sem horário = continuação da mensagem anterior (comum em e-mail).
            mensagens[-1].texto += "\n" + linha

    for campo in ("conversa", "canal", "atendente"):
        if campo not in cabecalho:
            raise ErroDeEntrada(f"{caminho.name}: falta '# {campo}: ...' no cabeçalho.")
    if not mensagens:
        raise ErroDeEntrada(f"{caminho.name}: nenhuma mensagem encontrada.")

    return Conversa(
        conversa_id=cabecalho["conversa"],
        canal=cabecalho["canal"].lower(),
        atendente=cabecalho["atendente"],
        mensagens=mensagens,
    )


def carregar_entrada(caminho: str | Path) -> list[Conversa]:
    """Carrega um arquivo .csv, um arquivo .txt ou uma pasta com vários deles."""
    caminho = Path(caminho)
    if not caminho.exists():
        raise ErroDeEntrada(f"Não encontrei '{caminho}'.")

    arquivos = sorted(caminho.iterdir()) if caminho.is_dir() else [caminho]
    conversas: list[Conversa] = []
    for arquivo in arquivos:
        if arquivo.suffix.lower() == ".csv":
            conversas.extend(carregar_csv(arquivo))
        elif arquivo.suffix.lower() == ".txt":
            conversas.append(carregar_txt(arquivo))

    if not conversas:
        raise ErroDeEntrada(f"Nenhuma conversa encontrada em '{caminho}'.")

    ids = [c.conversa_id for c in conversas]
    repetidos = {i for i in ids if ids.count(i) > 1}
    if repetidos:
        raise ErroDeEntrada(f"conversa_id repetido: {', '.join(sorted(repetidos))}.")
    return conversas
