"""
Ponto de entrada do executável (lupa-cx.exe).

- Dois cliques: abre a janela.
- Pelo terminal com argumentos (ex.: lupa-cx.exe --demo): roda a linha de comando.
"""

import sys

if __name__ == "__main__":
    if len(sys.argv) > 1:
        from lupa_cx.__main__ import main

        sys.exit(main())
    else:
        from lupa_cx.janela import abrir_janela

        abrir_janela()
