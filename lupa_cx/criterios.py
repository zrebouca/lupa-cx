"""
Leitura do arquivo de critérios (config/criterios.yaml).

A ideia é que qualquer líder de qualidade consiga mudar a régua de avaliação
editando o YAML, sem tocar no código.
"""

from dataclasses import dataclass, field
from pathlib import Path

import yaml

TIPOS_VALIDOS = ("ia", "metrica")


class ErroDeConfiguracao(Exception):
    """Erro amigável quando o YAML de critérios tem algum problema."""


@dataclass
class Criterio:
    id: str
    nome: str
    peso: float
    tipo: str
    descricao: str
    escala: dict[int, str] = field(default_factory=dict)
    metas_minutos: dict[str, float] = field(default_factory=dict)


@dataclass
class Configuracao:
    empresa: str
    criterios: list[Criterio]
    categorias_de_atrito: list[str]

    @property
    def criterios_ia(self) -> list[Criterio]:
        """Só os critérios que a IA avalia."""
        return [c for c in self.criterios if c.tipo == "ia"]

    def por_id(self, criterio_id: str) -> Criterio:
        for c in self.criterios:
            if c.id == criterio_id:
                return c
        raise KeyError(criterio_id)


def carregar_criterios(caminho: str | Path) -> Configuracao:
    caminho = Path(caminho)
    if not caminho.exists():
        raise ErroDeConfiguracao(f"Arquivo de critérios não encontrado: {caminho}")

    try:
        dados = yaml.safe_load(caminho.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as erro:
        raise ErroDeConfiguracao(f"O YAML de critérios tem um erro de formatação: {erro}")
    lista = dados.get("criterios") or []
    if not lista:
        raise ErroDeConfiguracao("O YAML precisa ter pelo menos um item em 'criterios'.")

    criterios: list[Criterio] = []
    ids_vistos: set[str] = set()
    for item in lista:
        for obrigatorio in ("id", "nome", "peso", "tipo", "descricao"):
            if obrigatorio not in item:
                raise ErroDeConfiguracao(f"Critério sem o campo '{obrigatorio}': {item}")

        if item["tipo"] not in TIPOS_VALIDOS:
            raise ErroDeConfiguracao(
                f"Critério '{item['id']}': tipo deve ser {' ou '.join(TIPOS_VALIDOS)}."
            )
        if item["id"] in ids_vistos:
            raise ErroDeConfiguracao(f"Critério repetido: '{item['id']}'.")
        if float(item["peso"]) <= 0:
            raise ErroDeConfiguracao(f"Critério '{item['id']}': o peso precisa ser maior que 0.")
        if item["tipo"] == "metrica" and not item.get("metas_minutos"):
            raise ErroDeConfiguracao(f"Critério '{item['id']}': métrica precisa de 'metas_minutos'.")

        ids_vistos.add(item["id"])
        criterios.append(
            Criterio(
                id=item["id"],
                nome=item["nome"],
                peso=float(item["peso"]),
                tipo=item["tipo"],
                descricao=" ".join(str(item["descricao"]).split()),
                escala={int(k): v for k, v in (item.get("escala") or {}).items()},
                metas_minutos={k: float(v) for k, v in (item.get("metas_minutos") or {}).items()},
            )
        )

    categorias = dados.get("categorias_de_atrito") or ["outro"]
    if "outro" not in categorias:
        categorias.append("outro")

    return Configuracao(
        empresa=dados.get("empresa_ficticia", "Empresa fictícia"),
        criterios=criterios,
        categorias_de_atrito=categorias,
    )
