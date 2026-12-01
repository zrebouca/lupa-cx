"""
Gera os prints e o GIF usados no README a partir do relatório de demonstração.

Uso (depois de rodar `python -m lupa_cx --demo --saida exemplos/relatorio_demo`):
    pip install -r requirements-dev.txt
    python scripts/gerar_prints.py

Usa o Google Chrome já instalado no computador (não baixa navegador).
"""

from io import BytesIO
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
RELATORIO = RAIZ / "exemplos" / "relatorio_demo" / "relatorio.html"
PASTA = RAIZ / "docs"


def main():
    PASTA.mkdir(exist_ok=True)
    with sync_playwright() as p:
        navegador = p.chromium.launch(channel="chrome")
        pagina = navegador.new_page(viewport={"width": 1180, "height": 760}, device_scale_factor=1)
        pagina.goto(RELATORIO.as_uri())

        # 1) Visão geral: indicadores + mapa de calor
        pagina.screenshot(path=PASTA / "visao_geral.png")

        # 2) Ofensores
        pagina.locator("h2", has_text="Principais ofensores").scroll_into_view_if_needed()
        pagina.evaluate("window.scrollBy(0, -20)")
        pagina.screenshot(path=PASTA / "ofensores.png")

        # 3) Coaching GROW
        pagina.locator("h2", has_text="Plano de coaching").evaluate("e => e.scrollIntoView()")
        pagina.screenshot(path=PASTA / "coaching_grow.png")

        # 4) Uma conversa aberta (C007 tem a evidência que não confere)
        conversa = pagina.locator("details.conversa", has_text="C007")
        conversa.evaluate("e => { e.open = true; e.scrollIntoView(); }")
        pagina.screenshot(path=PASTA / "conversa_detalhe.png")

        # 5) GIF rolando a página do topo até a conversa aberta
        quadros = []
        pagina.evaluate("window.scrollTo(0, 0)")
        alvo = pagina.evaluate("document.querySelector('details[open]').getBoundingClientRect().top + window.scrollY")
        passos = 28
        for i in range(passos + 1):
            pagina.evaluate(f"window.scrollTo(0, {alvo * i / passos})")
            imagem = Image.open(BytesIO(pagina.screenshot())).convert("RGB")
            imagem = imagem.resize((imagem.width * 3 // 4, imagem.height * 3 // 4))
            quadros.append(imagem)
        duracoes = [1600] + [90] * (passos - 1) + [2600]
        quadros[0].save(
            PASTA / "demo.gif", save_all=True, append_images=quadros[1:],
            duration=duracoes, loop=0, optimize=True,
        )
        navegador.close()
    print(f"Prints salvos em {PASTA}")


if __name__ == "__main__":
    main()
