<img src="docs/logo.png" alt="Lupa CX logo" width="96" align="right">

# Lupa CX

**An AI agent that audits customer support conversations and produces a quality report with a coaching plan for each agent.**

[Versão em português](README.md)

![Report demo](docs/demo.gif)

> The code, comments and sample data are in Brazilian Portuguese. The report is generated in Portuguese too.

---

## Why I built this

I know the customer conversation from every side: **I've handled tickets, audited quality, tested software and led a team of 22 people.**

Anyone who has done quality monitoring knows the drill: read each conversation, score every criterion, copy the excerpt that backs the score, find the team's patterns and, finally, turn all of it into feedback the agent can actually use. It matters, but it's slow, and the sample ends up small.

Lupa CX ("CX Magnifier") does the repetitive part with AI and leaves leaders with what matters: **talking to people and developing the team.**

## What it does

1. **Reads conversations** from chat or email (CSV or TXT).
2. **Scores each conversation** against criteria configured in YAML: empathy, clarity, first contact resolution, procedure compliance and tone. Every score comes with a **justification and an evidence excerpt**.
3. **Computes response time in code** (no AI), with a target per channel.
4. **Checks that every evidence excerpt actually exists in the conversation.** If the AI quotes something that isn't there, the report flags it for human review (⚠).
5. **Lists friction points** and builds the team's **top offenders ranking**.
6. **Suggests a better reply** for the message that most needed it (before × after).
7. **Builds a GROW coaching plan** (Goal, Reality, Options, Way forward) for each agent.
8. Outputs a single-file **HTML report** and a **JSON** file.

| Overview | Top offenders |
|---|---|
| ![KPIs and heatmap](docs/visao_geral.png) | ![Offenders ranking](docs/ofensores.png) |

| GROW coaching per agent | Conversation detail |
|---|---|
| ![GROW plan](docs/coaching_grow.png) | ![Conversation with evidence](docs/conversa_detalhe.png) |

## How to use

### Easiest: the Windows executable

Download `Lupa-CX-portavel.zip` from the repository's **Releases** page, unzip it and double-click **`lupa-cx.exe`**. No Python needed.

![Lupa CX window](docs/janela.png)

1. **Rodar demonstração** (run demo): builds the report from the sample conversations, no API key needed.
2. **IA e chave da API** (AI and API key): choose **Gemini (free)** or Claude, click *Pegar minha chave* (get my key), paste it and click *Salvar chave*. It's stored in a `.env` file next to the program.
3. **Auditar com IA** (audit with AI): pick a CSV/TXT file or a folder. The report opens in your browser and is saved in `saida\`.

> Windows may show "Windows protected your PC" because the program isn't code-signed. Click *More info* → *Run anyway*.

To build it yourself: `pip install -r requirements-dev.txt`, then `powershell -ExecutionPolicy Bypass -File build_exe.ps1`. Output goes to `dist\lupa-cx\`.

### With Python (any OS)

Requires **Python 3.10+**.

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux/Mac
pip install -r requirements.txt

# Demo mode: no API key needed
python -m lupa_cx --demo
```

Open `saida/relatorio.html` in your browser.

### With the real AI (free with Gemini)

Lupa CX works with two AI providers:

| AI | Cost | Get a key | `.env` variable |
|---|---|---|---|
| **Gemini (Google)**, default | free tier | [aistudio.google.com/apikey](https://aistudio.google.com/apikey) | `GEMINI_API_KEY` |
| Claude (Anthropic) | pay as you go | [console.anthropic.com](https://console.anthropic.com/settings/keys) | `ANTHROPIC_API_KEY` |

1. Create a key (Gemini's is free, no credit card).
2. Copy `.env.exemplo` to `.env` and paste the key. `.env` is git-ignored.
3. Run:

```bash
python -m lupa_cx --entrada dados/conversas_exemplo.csv
python -m lupa_cx --entrada dados/txt
```

To use Claude: `--provedor claude` or `LUPA_PROVEDOR=claude` in `.env`. Default models are `gemini-flash-latest` and `claude-opus-5-5` (override with `LUPA_MODELO`). Each conversation is one API call, plus one call per agent for the coaching plan.

> **Gemini free tier:** it has a per-minute request limit; Lupa CX waits and retries automatically. Google may use free-tier content to improve its products, so **don't send real customer conversations** on that tier. This project's sample data is fictitious.

## Design decisions (a QA mindset)

- **AI judges text, code counts.** Response time is an exact number, so code computes it.
- **Every score needs proof.** The AI must quote the conversation verbatim and the code verifies it. Demo mode includes one paraphrased excerpt on purpose (conversation C007) to show the check working.
- **Fixed output format.** The SDK validates the AI's JSON against Pydantic models (structured outputs), so the report never breaks on a missing field.
- **One failed conversation doesn't stop the batch.** It's listed as "not evaluated" and the rest goes on.
- **AI supports, humans decide.** The report is a starting point for monitoring and feedback, with human review.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

33 tests: CSV/TXT parsing, YAML validation, response time scoring, evidence checking, weighted score, offenders ranking, the full demo pipeline, and the Gemini and Claude calls with fake clients (no network, no cost), including the free-tier retry.

## About the data

**All data is fictitious**, created for this demo: the store "Moda Brisa", customers, agents and orders don't exist. No real company or customer data was used. Demo-mode results were written to show the output format; they don't come from an API call. If you use real conversations, anonymize them first and follow your company's data policy.

## Author

Built by **Mateus Rebouças** — customer support, quality (QA) and AI. [GitHub](https://github.com/zrebouca)

MIT License.
