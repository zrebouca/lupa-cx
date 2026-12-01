"""
Desenha o logo do Lupa CX (lupa sobre um balão de conversa) e gera:
- lupa_cx/assets/logo.png  (usado na janela do programa)
- lupa_cx/assets/logo.ico  (ícone do .exe)
- docs/logo.png            (usado no README)

Uso: python scripts/gerar_logo.py   (precisa do Pillow: pip install pillow)
"""

from pathlib import Path

from PIL import Image, ImageDraw

RAIZ = Path(__file__).resolve().parent.parent
TAMANHO = 1024  # desenha grande e reduz depois, para ficar com bordas suaves

VERDE = (15, 118, 110)
VERDE_ESCURO = (17, 78, 74)
BRANCO = (255, 255, 255)
AMARELO = (251, 191, 36)


def desenhar() -> Image.Image:
    img = Image.new("RGBA", (TAMANHO, TAMANHO), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = TAMANHO / 100  # trabalha numa grade de 0 a 100

    # Fundo: quadrado arredondado verde
    d.rounded_rectangle([0, 0, TAMANHO - 1, TAMANHO - 1], radius=int(22 * s), fill=VERDE)

    # Balão de conversa (atrás da lupa)
    d.rounded_rectangle([14 * s, 16 * s, 70 * s, 56 * s], radius=int(10 * s), fill=BRANCO)
    d.polygon([(24 * s, 54 * s), (22 * s, 68 * s), (38 * s, 55 * s)], fill=BRANCO)
    # "Linhas de texto" dentro do balão
    for y, largura in ((27, 40), (36, 30), (45, 20)):
        d.rounded_rectangle(
            [22 * s, y * s, (22 + largura) * s, (y + 4) * s], radius=int(2 * s), fill=VERDE_ESCURO
        )

    # Lupa: aro + cabo
    cx, cy, r = 62 * s, 58 * s, 20 * s
    d.line([(cx + 13 * s, cy + 13 * s), (88 * s, 86 * s)], fill=AMARELO, width=int(11 * s))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=VERDE, outline=AMARELO, width=int(7 * s))
    # Visto (check) dentro da lente: "qualidade aprovada"
    d.line(
        [(cx - 9 * s, cy + 1 * s), (cx - 2 * s, cy + 8 * s), (cx + 10 * s, cy - 7 * s)],
        fill=BRANCO, width=int(5.5 * s), joint="curve",
    )
    return img


def main():
    logo = desenhar()
    assets = RAIZ / "lupa_cx" / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    (RAIZ / "docs").mkdir(exist_ok=True)

    pequeno = logo.resize((256, 256), Image.LANCZOS)
    pequeno.save(assets / "logo.png")
    pequeno.save(RAIZ / "docs" / "logo.png")
    logo.save(assets / "logo.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("Logo gerado em lupa_cx/assets e docs/")


if __name__ == "__main__":
    main()
