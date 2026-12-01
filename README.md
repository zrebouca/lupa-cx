<img src="docs/logo.png" alt="Logo do Lupa CX" width="96" align="right">

# Lupa CX

**Agente de IA que audita conversas de atendimento ao cliente e gera um relatório de qualidade com plano de coaching para cada atendente.**

[English version](README.en.md)

![Demonstração do relatório](docs/demo.gif)

---

## Por que eu criei isso

Eu conheço a conversa com o cliente de todos os lados: **atendi, auditei qualidade, testei sistemas e liderei um time de 22 pessoas.**

Quem já fez monitoria de qualidade sabe como é: ler conversa por conversa, dar nota em cada critério, copiar o trecho que justifica a nota, achar o padrão do time e, no fim, transformar tudo isso em um feedback que o atendente consiga usar. É um trabalho importante, mas lento, e a amostra acaba pequena.

O Lupa CX faz a parte repetitiva com IA e deixa para a liderança o que importa: **conversar com as pessoas e desenvolver o time.**

## O que ele faz

1. **Lê conversas** de chat ou e-mail (CSV ou TXT).
2. **Avalia cada conversa** por critérios configuráveis em YAML: empatia, clareza, resolução no primeiro contato, cumprimento de procedimento e tom. Cada nota vem com **justificativa e trecho de evidência**.
3. **Calcula o tempo de resposta pelo código** (sem IA), com meta por canal.
4. **Confere se cada evidência existe mesmo na conversa.** Se a IA citar algo que não está lá, o relatório marca o item para revisão humana (⚠).
5. **Aponta os pontos de atrito** e monta o **ranking dos principais ofensores** do time.
6. **Sugere uma resposta melhor** para a mensagem que mais precisava melhorar (antes × depois).
7. **Gera um plano de coaching GROW** (Objetivo, Realidade, Opções e Próximos passos) para cada atendente.
8. Entrega tudo em um **relatório HTML** (um arquivo só, abre em qualquer navegador) e em **JSON**.

| Visão geral | Principais ofensores |
|---|---|
| ![Indicadores e mapa de calor](docs/visao_geral.png) | ![Ranking de ofensores](docs/ofensores.png) |

| Coaching GROW por atendente | Detalhe de uma conversa |
|---|---|
| ![Plano GROW](docs/coaching_grow.png) | ![Conversa com evidências](docs/conversa_detalhe.png) |

## Como usar

### Jeito mais fácil: o executável (Windows)

Baixe o `Lupa-CX-portavel.zip` na página de **Releases** do repositório, descompacte e dê dois cliques em **`lupa-cx.exe`**. Não precisa instalar Python.

![Janela do Lupa CX](docs/janela.png)

1. **Rodar demonstração**: gera o relatório com as conversas de exemplo, sem chave de API.
2. **IA e chave da API**: escolha **Gemini (grátis)** ou Claude, clique em *Pegar minha chave*, cole a chave e clique em *Salvar chave*. Ela fica no arquivo `.env`, ao lado do programa.
3. **Auditar com IA**: escolha um arquivo CSV/TXT ou uma pasta e clique em *Auditar com IA*. O relatório abre sozinho no navegador e fica salvo em `saida\`.

O botão *Editar critérios* abre o `config\criterios.yaml` para você ajustar a régua.

> O Windows pode mostrar o aviso "O Windows protegeu o computador", porque o programa não tem assinatura digital paga. Clique em *Mais informações* → *Executar assim mesmo*.

Para gerar o executável a partir do código: `pip install -r requirements-dev.txt` e depois `powershell -ExecutionPolicy Bypass -File build_exe.ps1`. Ele sai em `dist\lupa-cx\`.

### Pelo Python (qualquer sistema)

Precisa de **Python 3.10 ou mais novo**.

```bash
# 1. Crie um ambiente virtual e instale as dependências
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux/Mac
pip install -r requirements.txt

# 2. Rode a demonstração (não precisa de chave de API)
python -m lupa_cx --demo
```

Abra o arquivo `saida/relatorio.html` no navegador. Pronto.

Prefere a janela? Rode `python -m lupa_cx.janela`.

### Com a IA de verdade (grátis com o Gemini)

O Lupa CX funciona com duas IAs:

| IA | Custo | Onde pegar a chave | Variável no `.env` |
|---|---|---|---|
| **Gemini (Google)**, padrão | plano gratuito | [aistudio.google.com/apikey](https://aistudio.google.com/apikey) | `GEMINI_API_KEY` |
| Claude (Anthropic) | pago por uso | [console.anthropic.com](https://console.anthropic.com/settings/keys) | `ANTHROPIC_API_KEY` |

1. Crie a chave (a do Gemini é gratuita e não pede cartão).
2. Copie `.env.exemplo` para `.env` e cole a chave. O `.env` fica fora do Git.
3. Rode:

```bash
python -m lupa_cx --entrada dados/conversas_exemplo.csv
python -m lupa_cx --entrada dados/txt              # uma pasta com arquivos .txt
python -m lupa_cx --entrada minhas_conversas.csv --criterios config/criterios.yaml --saida saida/novembro
```

Para usar o Claude: `--provedor claude` ou `LUPA_PROVEDOR=claude` no `.env`. Os modelos padrão são `gemini-flash-latest` e `claude-opus-5-5`; dá para trocar com `LUPA_MODELO`. Cada conversa usa uma chamada à API, e cada atendente mais uma (para o plano de coaching).

> **Plano gratuito do Gemini:** tem limite de chamadas por minuto. Quando o limite estoura, o Lupa CX espera e tenta de novo sozinho. O Google pode usar o conteúdo enviado no plano gratuito para melhorar os produtos dele, então **não envie conversas reais de clientes** nesse plano. Os dados de exemplo deste projeto são fictícios.

## Formato das conversas

**CSV**: uma linha por mensagem.

```csv
conversa_id,canal,atendente,data_hora,autor,mensagem
C001,chat,Bruna,2026-11-03 09:00:10,cliente,"Oi, meu pedido 48213 era pra chegar ontem..."
C001,chat,Bruna,2026-11-03 09:01:05,atendente,"Oi, Juliana! Entendo a preocupação..."
```

**TXT**: uma conversa por arquivo (veja [dados/txt/C013.txt](dados/txt/C013.txt)).

```text
# conversa: C013
# canal: chat
# atendente: Bruna
[2026-11-08 14:00] Cliente: Oi, o site cobrou frete...
[2026-11-08 14:01] Atendente: Oi! Que bom que você avisou...
```

## Critérios configuráveis

Os critérios ficam em [config/criterios.yaml](config/criterios.yaml). Cada um tem nome, peso, descrição e uma escala de 1 a 5 que a IA usa como régua. Quer avaliar "oferta de produto" ou "uso do nome do cliente"? Adicione no YAML, sem mexer no código.

```yaml
- id: clareza
  nome: Clareza
  peso: 2
  tipo: ia
  descricao: As mensagens são fáceis de entender, com próximos passos e prazos explícitos.
  escala:
    1: Confuso, usa termos internos, cliente não sabe o que vai acontecer.
    3: Entendível, mas faltam prazo ou próximo passo.
    5: Direto, organizado, com o que acontece, quando e o que o cliente precisa fazer.
```

## Como funciona por dentro

```text
conversas (CSV/TXT)
      │
      ▼
 ┌──────────────┐   critérios do YAML viram as instruções da IA
 │ Gemini/Claude│── resposta em JSON validado (structured outputs + Pydantic)
 └──────────────┘
      │ notas, justificativas, evidências, atritos, resposta sugerida
      ▼
 ┌──────────────────────────────┐
 │  Código Python (sem IA)       │ tempo de resposta pelos horários
 │                               │ confere cada evidência na conversa
 │                               │ nota geral ponderada (0 a 100)
 │                               │ médias por atendente e ofensores
 └──────────────────────────────┘
      │
      ▼
 Gemini/Claude ── plano GROW por atendente
      │
      ▼
 relatorio.html + resultado.json
```

Decisões que tomei como QA:

- **IA para julgar texto, código para contar.** Tempo de resposta é um número exato, então é calculado pelo código, não estimado pela IA.
- **Toda nota precisa de prova.** A IA é obrigada a copiar o trecho literal da conversa, e o código confere. O modo demo tem uma evidência parafraseada de propósito (conversa C007) para mostrar a trava funcionando.
- **Resposta em formato fixo.** O SDK valida o JSON da IA contra os modelos Pydantic, então o relatório nunca quebra por um campo faltando.
- **Uma conversa com erro não derruba o lote.** Ela aparece no relatório como "não avaliada" e o resto continua.
- **A IA apoia, não substitui.** O relatório é ponto de partida para a monitoria e o feedback, com revisão humana.

## Testes

```bash
pip install -r requirements-dev.txt
pytest
```

São 33 testes: leitura de CSV/TXT, validação do YAML, nota de tempo, checagem de evidência, pesos da nota geral, ranking de ofensores, o fluxo completo no modo demo e as chamadas ao Gemini e ao Claude com clientes falsos (sem internet e sem custo), incluindo a espera quando o limite gratuito estoura.

## Estrutura

```text
lupa_cx_exe.py       entrada do executável (janela ou linha de comando)
build_exe.ps1        gera o .exe com PyInstaller
lupa_cx/
  __main__.py        linha de comando e fluxo completo
  janela.py          interface gráfica (Tkinter)
  assets/            logo e ícone
  conversas.py       leitura de CSV e TXT
  criterios.py       leitura e validação do YAML
  avaliador.py       chamadas ao Gemini e ao Claude, e modo demo
  auditoria.py       junta IA + métricas e confere evidências
  metricas.py        tempo de resposta
  analise.py         médias, resolução no 1º contato, ofensores
  relatorio.py       gera o HTML
  templates/         modelo do relatório
config/criterios.yaml
dados/               conversas fictícias de exemplo
exemplos/            resultados do modo demo e relatório pronto
tests/
```

## Sobre os dados

**Todos os dados são fictícios**, criados para esta demonstração: a loja "Moda Brisa", os clientes, os atendentes e os pedidos não existem. Nenhum dado real de empresa ou cliente foi usado. Os resultados do modo `--demo` foram escritos para demonstrar o formato de saída; não vêm de uma chamada à API.

Se for usar com conversas reais, anonimize antes (nomes, e-mails, telefones, documentos) e siga a política de dados e a LGPD da sua empresa.

## Próximos passos

- [ ] Calibração: comparar as notas da IA com as de um auditor humano e medir a concordância.
- [ ] Painel com evolução das notas ao longo do tempo.
- [ ] Leitura direta de exportações de ferramentas de atendimento.
- [ ] Anonimização automática de dados pessoais antes da auditoria.

## Autor

Feito por **Mateus Rebouças** — atendimento, qualidade (QA) e IA.
[GitHub](https://github.com/zrebouca)

Licença MIT.
