"""
Avaliadores: quem "lê" a conversa e devolve a auditoria.

Existem três, com os MESMOS métodos, para o resto do programa não precisar
saber qual está sendo usado:

- AvaliadorGemini: chama a API do Gemini, do Google (GEMINI_API_KEY no .env).
  É o padrão porque tem plano gratuito.
- AvaliadorClaude: chama a API do Claude, da Anthropic (ANTHROPIC_API_KEY no .env).
  Pago por uso, para quem tiver créditos.
- AvaliadorDemo: lê resultados de exemplo já prontos de um arquivo JSON.
  Serve para rodar o projeto sem chave e sem custo.

Qual usar é escolhido por LUPA_PROVEDOR no .env ("gemini" ou "claude").
"""

import json
import os
import time
from pathlib import Path

from .criterios import Configuracao
from .modelos import AuditoriaIA, Conversa, PlanoGROW

PROVEDOR_PADRAO = "gemini"
MODELO_PADRAO = "claude-opus-5-5"  # Claude
MODELO_PADRAO_GEMINI = "gemini-flash-latest"  # sempre o Flash mais recente do plano gratuito

# Nome da variável da chave de cada provedor (no .env)
VARIAVEL_DA_CHAVE = {"gemini": "GEMINI_API_KEY", "claude": "ANTHROPIC_API_KEY"}


class ErroDoAvaliador(Exception):
    """Erro amigável quando a avaliação não pode ser feita."""


# ------------------------------------------------------------------
# Prompts
# ------------------------------------------------------------------
def montar_prompt_de_auditoria(config: Configuracao) -> str:
    """Monta as instruções (system prompt) a partir do YAML de critérios."""
    blocos_de_criterio = []
    for c in config.criterios_ia:
        escala = "\n".join(f"    {nota}: {texto}" for nota, texto in sorted(c.escala.items()))
        blocos_de_criterio.append(
            f"- id: {c.id}\n  nome: {c.nome}\n  o que avaliar: {c.descricao}\n"
            f"  escala (1 a 5; notas 2 e 4 ficam entre as descritas):\n{escala}"
        )

    categorias = ", ".join(config.categorias_de_atrito)

    return f"""Você é analista de qualidade de atendimento ao cliente da {config.empresa}.
Sua tarefa é auditar UMA conversa entre cliente e atendente, com olhar justo e construtivo,
como num processo de monitoria de qualidade.

Critérios a avaliar (avalie todos, um item por critério, usando o id exato):
{chr(10).join(blocos_de_criterio)}

Regras:
1. Dê nota inteira de 1 a 5 para cada critério, seguindo a escala.
2. A justificativa explica a nota em 1 ou 2 frases, citando o comportamento observado.
3. A evidência é um trecho COPIADO LITERALMENTE da conversa (de preferência de uma
   mensagem do atendente), sem mudar nenhuma palavra. Se precisar, copie só parte
   da frase. Nunca invente nem parafraseie: a evidência é conferida automaticamente.
4. Pontos de atrito: liste o que incomodou ou atrasou o cliente. Use só estas
   categorias: {categorias}. Se a conversa não teve atrito, devolva a lista vazia.
5. Resposta sugerida: escolha a mensagem do atendente que mais precisava melhorar,
   copie-a em mensagem_original e reescreva-a como um atendente nota 5 escreveria,
   sem prometer o que a empresa não pode cumprir.
6. Não avalie o tempo de resposta: ele é calculado à parte.
7. Escreva em português do Brasil."""


PROMPT_DE_COACHING = """Você é líder de qualidade de atendimento e vai montar um plano de
coaching individual no modelo GROW para um atendente, a partir dos resultados das
auditorias dele. O plano deve ser:
- específico (cita comportamentos reais das conversas, não genéricos);
- mensurável (o objetivo tem número e prazo, ex.: "chegar a nota 4 em clareza em 30 dias");
- humano (começa reconhecendo o ponto forte, sem tom de punição);
- prático (próximos passos com ação concreta e prazo, ex.: "até sexta: ...").
Foque no critério com maior impacto para o cliente. Escreva em português do Brasil."""


def montar_resumo_para_coaching(atendente: str, dados_do_atendente: dict) -> str:
    """Transforma os números do atendente em texto para a IA montar o GROW."""
    linhas = [f"Atendente: {atendente}"]
    linhas.append(f"Conversas auditadas: {dados_do_atendente['conversas']}")
    linhas.append(f"Nota geral média (0-100): {dados_do_atendente['nota_geral']:.0f}")
    linhas.append("Média por critério (1 a 5):")
    for nome, media in dados_do_atendente["medias_por_nome"].items():
        linhas.append(f"  - {nome}: {media:.1f}")
    linhas.append("Resumo de cada conversa e pontos de atrito:")
    for item in dados_do_atendente["detalhes"]:
        linhas.append(f"  - {item}")
    return "\n".join(linhas)


# ------------------------------------------------------------------
# Avaliador com a API do Claude
# ------------------------------------------------------------------
class AvaliadorClaude:
    def __init__(self, config: Configuracao, modelo: str | None = None, cliente=None):
        self.config = config
        self.modelo = modelo or os.getenv("LUPA_MODELO") or MODELO_PADRAO
        self.prompt_de_auditoria = montar_prompt_de_auditoria(config)

        if cliente is not None:
            # Usado nos testes, para não chamar a API de verdade.
            self.cliente = cliente
        else:
            import anthropic  # importado aqui para o modo demo funcionar sem o pacote

            if not os.getenv("ANTHROPIC_API_KEY"):
                raise ErroDoAvaliador(
                    "ANTHROPIC_API_KEY não encontrada. Crie o arquivo .env (veja .env.exemplo) "
                    "ou rode com --demo para ver o resultado de exemplo."
                )
            self.cliente = anthropic.Anthropic()

    def _chamar_claude(self, system: str, texto_do_usuario: str, formato):
        """
        Faz uma chamada ao Claude pedindo a resposta no formato da classe `formato`.

        - messages.parse: o SDK converte a classe Pydantic em JSON Schema e já
          devolve o objeto pronto em `parsed_output`.
        - effort "medium": bom equilíbrio entre qualidade e custo para esta tarefa.
        - fallbacks "default": se o modelo recusar a tarefa por engano (falso positivo
          dos filtros de segurança), a própria API tenta de novo com outro modelo.
        """
        import anthropic

        try:
            resposta = self.cliente.beta.messages.parse(
                model=self.modelo,
                max_tokens=16000,
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                output_config={"effort": "medium"},
                system=system,
                messages=[{"role": "user", "content": texto_do_usuario}],
                output_format=formato,
            )
        except anthropic.AuthenticationError:
            raise ErroDoAvaliador("Chave da API inválida. Confira ANTHROPIC_API_KEY no .env.")
        except anthropic.RateLimitError:
            raise ErroDoAvaliador("Limite de uso da API atingido. Espere um pouco e tente de novo.")
        except anthropic.APIConnectionError:
            raise ErroDoAvaliador("Sem conexão com a API. Confira sua internet.")
        except anthropic.APIStatusError as erro:
            raise ErroDoAvaliador(f"A API respondeu com erro {erro.status_code}: {erro.message}")

        if resposta.stop_reason == "refusal":
            raise ErroDoAvaliador("O modelo recusou esta avaliação.")
        if resposta.stop_reason == "max_tokens":
            raise ErroDoAvaliador("A resposta foi cortada (max_tokens). Tente uma conversa menor.")
        if resposta.parsed_output is None:
            raise ErroDoAvaliador("A IA não devolveu a resposta no formato esperado.")
        return resposta.parsed_output

    def avaliar_conversa(self, conversa: Conversa) -> AuditoriaIA:
        texto = (
            f"Conversa {conversa.conversa_id} | canal: {conversa.canal} | "
            f"atendente: {conversa.atendente}\n\n{conversa.como_texto()}"
        )
        return self._chamar_claude(self.prompt_de_auditoria, texto, AuditoriaIA)

    def gerar_coaching(self, atendente: str, resumo: str) -> PlanoGROW:
        return self._chamar_claude(PROMPT_DE_COACHING, resumo, PlanoGROW)


# ------------------------------------------------------------------
# Avaliador com a API do Gemini (plano gratuito)
# ------------------------------------------------------------------
class AvaliadorGemini:
    # O plano gratuito limita quantas chamadas cabem por minuto. Quando o limite
    # estoura (erro 429), esperamos um pouco e tentamos de novo.
    TENTATIVAS = 4
    ESPERA_SEGUNDOS = 20

    def __init__(self, config: Configuracao, modelo: str | None = None, cliente=None, log=print):
        self.config = config
        self.modelo = modelo or os.getenv("LUPA_MODELO") or MODELO_PADRAO_GEMINI
        self.prompt_de_auditoria = montar_prompt_de_auditoria(config)
        self.log = log

        if cliente is not None:
            self.cliente = cliente  # usado nos testes
        else:
            from google import genai  # importado aqui para o modo demo funcionar sem o pacote

            chave = os.getenv("GEMINI_API_KEY")
            if not chave:
                raise ErroDoAvaliador(
                    "GEMINI_API_KEY não encontrada. Crie uma chave grátis em "
                    "https://aistudio.google.com/apikey e salve no .env (ou na janela), "
                    "ou rode com --demo para ver o resultado de exemplo."
                )
            self.cliente = genai.Client(api_key=chave)

    def _chamar_gemini(self, system: str, texto_do_usuario: str, formato):
        """
        Pede ao Gemini a resposta no formato da classe `formato`.

        - response_schema: o Gemini recebe o formato esperado e devolve JSON nesse formato.
        - response.parsed: o SDK já converte o JSON para o objeto Pydantic.
        """
        from google.genai import errors, types

        configuracao = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_schema=formato,
        )
        for tentativa in range(1, self.TENTATIVAS + 1):
            try:
                resposta = self.cliente.models.generate_content(
                    model=self.modelo, contents=texto_do_usuario, config=configuracao
                )
                break
            except errors.ClientError as erro:
                if erro.code == 429 and tentativa < self.TENTATIVAS:
                    self.log(f"    limite do plano gratuito atingido; aguardando {self.ESPERA_SEGUNDOS}s...")
                    time.sleep(self.ESPERA_SEGUNDOS)
                    continue
                if erro.code == 429:
                    raise ErroDoAvaliador("Limite do plano gratuito do Gemini atingido. Tente mais tarde.")
                if erro.code in (400, 401, 403) and "key" in str(erro).lower():
                    raise ErroDoAvaliador("Chave do Gemini inválida. Confira GEMINI_API_KEY.")
                if erro.code == 404:
                    raise ErroDoAvaliador(f"Modelo '{self.modelo}' não encontrado. Confira LUPA_MODELO.")
                raise ErroDoAvaliador(f"A API do Gemini respondeu com erro {erro.code}: {erro.message}")
            except errors.ServerError as erro:
                raise ErroDoAvaliador(f"O Gemini está instável (erro {erro.code}). Tente de novo.")
            except errors.APIError as erro:
                raise ErroDoAvaliador(f"Erro na API do Gemini: {erro}")
            except OSError:
                raise ErroDoAvaliador("Sem conexão com a API do Gemini. Confira sua internet.")

        resultado = resposta.parsed
        if resultado is None:
            raise ErroDoAvaliador("O Gemini não devolveu a resposta no formato esperado.")
        return resultado

    def avaliar_conversa(self, conversa: Conversa) -> AuditoriaIA:
        texto = (
            f"Conversa {conversa.conversa_id} | canal: {conversa.canal} | "
            f"atendente: {conversa.atendente}\n\n{conversa.como_texto()}"
        )
        return self._chamar_gemini(self.prompt_de_auditoria, texto, AuditoriaIA)

    def gerar_coaching(self, atendente: str, resumo: str) -> PlanoGROW:
        return self._chamar_gemini(PROMPT_DE_COACHING, resumo, PlanoGROW)


def criar_avaliador(config: Configuracao, provedor: str | None = None, log=print):
    """Cria o avaliador do provedor escolhido (parâmetro, LUPA_PROVEDOR ou o padrão)."""
    provedor = (provedor or os.getenv("LUPA_PROVEDOR") or PROVEDOR_PADRAO).strip().lower()
    if provedor == "gemini":
        return AvaliadorGemini(config, log=log)
    if provedor == "claude":
        return AvaliadorClaude(config)
    raise ErroDoAvaliador(f"Provedor '{provedor}' desconhecido. Use 'gemini' ou 'claude'.")


# ------------------------------------------------------------------
# Avaliador de demonstração (sem API)
# ------------------------------------------------------------------
class AvaliadorDemo:
    """Lê auditorias e planos de coaching já prontos de um arquivo JSON."""

    def __init__(self, caminho_json: str | Path):
        caminho_json = Path(caminho_json)
        if not caminho_json.exists():
            raise ErroDoAvaliador(f"Arquivo de demonstração não encontrado: {caminho_json}")
        dados = json.loads(caminho_json.read_text(encoding="utf-8"))
        self.auditorias = dados["auditorias"]
        self.coaching = dados["coaching"]
        self.modelo = "demonstração (resultados de exemplo, sem chamada à API)"

    def avaliar_conversa(self, conversa: Conversa) -> AuditoriaIA:
        if conversa.conversa_id not in self.auditorias:
            raise ErroDoAvaliador(
                f"A conversa {conversa.conversa_id} não tem resultado de exemplo. "
                "No modo demo, use dados/conversas_exemplo.csv."
            )
        return AuditoriaIA.model_validate(self.auditorias[conversa.conversa_id])

    def gerar_coaching(self, atendente: str, resumo: str) -> PlanoGROW:
        if atendente not in self.coaching:
            raise ErroDoAvaliador(f"Sem plano de coaching de exemplo para '{atendente}'.")
        return PlanoGROW.model_validate(self.coaching[atendente])
