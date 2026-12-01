"""
Modelos de dados do Lupa CX.

Aqui ficam as "fichas" que circulam pelo programa:
- Mensagem e Conversa: o que entra (as transcrições).
- Classes terminadas em "IA": o formato EXATO que pedimos para a IA devolver.
  O SDK do Claude transforma essas classes em um JSON Schema e garante
  que a resposta venha nesse formato (structured outputs).
- ResultadoConversa: o resultado final de uma conversa, depois de juntar
  a avaliação da IA com as métricas calculadas pelo código.

Usamos Pydantic porque ele valida os dados e converte para JSON com facilidade.
"""

from datetime import datetime

from pydantic import BaseModel, Field


# ------------------------------------------------------------------
# Entrada: conversas
# ------------------------------------------------------------------
class Mensagem(BaseModel):
    data_hora: datetime
    autor: str  # "cliente" ou "atendente"
    texto: str


class Conversa(BaseModel):
    conversa_id: str
    canal: str  # "chat" ou "email"
    atendente: str
    mensagens: list[Mensagem]

    def como_texto(self) -> str:
        """Devolve a conversa formatada, do jeito que a IA vai ler."""
        linhas = []
        for m in self.mensagens:
            horario = m.data_hora.strftime("%Y-%m-%d %H:%M")
            linhas.append(f"[{horario}] {m.autor.capitalize()}: {m.texto}")
        return "\n".join(linhas)


# ------------------------------------------------------------------
# Saída da IA (formato que o Claude devolve)
# ------------------------------------------------------------------
class AvaliacaoIA(BaseModel):
    criterio_id: str = Field(description="O id do critério, exatamente como no YAML.")
    nota: int = Field(description="Nota inteira de 1 a 5, seguindo a escala do critério.")
    justificativa: str = Field(description="Por que essa nota, em 1 ou 2 frases.")
    evidencia: str = Field(
        description="Trecho copiado LITERALMENTE da conversa que comprova a nota."
    )


class AtritoIA(BaseModel):
    categoria: str = Field(description="Uma das categorias de atrito da lista.")
    descricao: str = Field(description="O que gerou atrito para o cliente, em 1 frase.")


class RespostaSugeridaIA(BaseModel):
    mensagem_original: str = Field(
        description="A mensagem do atendente que mais precisava melhorar (copiada da conversa)."
    )
    versao_melhorada: str = Field(description="Como essa mensagem poderia ter sido escrita.")
    por_que: str = Field(description="O que a nova versão resolve, em 1 frase.")


class AuditoriaIA(BaseModel):
    avaliacoes: list[AvaliacaoIA]
    pontos_de_atrito: list[AtritoIA]
    resposta_sugerida: RespostaSugeridaIA
    resumo: str = Field(description="Resumo da conversa e da qualidade, em até 2 frases.")


class PlanoGROW(BaseModel):
    """Plano de coaching no modelo GROW (Goal, Reality, Options, Way forward)."""

    objetivo: str = Field(description="G - Goal: a meta de desenvolvimento, mensurável.")
    realidade: str = Field(description="R - Reality: onde o atendente está hoje, com dados.")
    opcoes: list[str] = Field(description="O - Options: 2 a 4 caminhos possíveis para evoluir.")
    proximos_passos: list[str] = Field(
        description="W - Way forward: ações combinadas, cada uma com prazo."
    )
    ponto_forte: str = Field(description="O que o atendente já faz bem e deve manter.")


# ------------------------------------------------------------------
# Resultado final (IA + métricas + checagens)
# ------------------------------------------------------------------
class AvaliacaoFinal(BaseModel):
    criterio_id: str
    nota: int
    justificativa: str
    evidencia: str
    # True quando o trecho de evidência foi encontrado na conversa.
    # É a nossa "trava" contra a IA inventar citações.
    evidencia_confere: bool
    origem: str  # "ia" ou "metrica"


class ResultadoConversa(BaseModel):
    conversa_id: str
    canal: str
    atendente: str
    nota_geral: float  # 0 a 100
    avaliacoes: list[AvaliacaoFinal]
    pontos_de_atrito: list[AtritoIA]
    resposta_sugerida: RespostaSugeridaIA
    resumo: str
