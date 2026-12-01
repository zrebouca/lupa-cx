"""
Janela do Lupa CX (interface gráfica com Tkinter, que já vem com o Python).

Abra com:  python -m lupa_cx.janela
No .exe, a janela abre sozinha com dois cliques.

A auditoria roda numa "thread" separada para a janela não travar enquanto
a IA trabalha. A thread manda as mensagens de progresso por uma fila (queue)
e a janela lê essa fila a cada 100 ms.
"""

import os
import queue
import threading
import webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from dotenv import load_dotenv, set_key

from .__main__ import (
    ARQUIVO_ENV,
    CRITERIOS_PADRAO,
    ENTRADA_DEMO,
    PASTA_DO_PROJETO,
    PASTA_DO_USUARIO,
    RESULTADOS_DEMO,
    executar,
)
from .avaliador import (
    PROVEDOR_PADRAO,
    VARIAVEL_DA_CHAVE,
    AvaliadorDemo,
    ErroDoAvaliador,
    criar_avaliador,
)
from .conversas import ErroDeEntrada
from .criterios import ErroDeConfiguracao, carregar_criterios

# Opções da caixa de escolha de IA: texto mostrado -> provedor
PROVEDORES = {
    "Gemini (Google) · plano gratuito": "gemini",
    "Claude (Anthropic) · pago por uso": "claude",
}
LINK_DA_CHAVE = {
    "gemini": "https://aistudio.google.com/apikey",
    "claude": "https://console.anthropic.com/settings/keys",
}

# Cores da marca (as mesmas do logo e do relatório)
VERDE = "#0f766e"
VERDE_ESCURO = "#114e4a"
FUNDO = "#f6f7f9"
CARTAO = "#ffffff"
TEXTO = "#1b1f24"
TEXTO_2 = "#4a5360"
FONTE = "Segoe UI"


class JanelaLupa:
    def __init__(self, raiz: tk.Tk):
        self.raiz = raiz
        self.fila: queue.Queue = queue.Queue()
        self.ultimo_relatorio: Path | None = None
        self.rodando = False

        load_dotenv(ARQUIVO_ENV)
        self._montar_janela()
        self._atualizar_status_da_chave()
        self.raiz.after(100, self._ler_fila)

    # ------------------------------------------------------------------
    # Montagem da tela
    # ------------------------------------------------------------------
    def _montar_janela(self):
        r = self.raiz
        r.title("Lupa CX · Auditoria de atendimento com IA")
        r.configure(bg=FUNDO)
        r.geometry("760x800")
        r.minsize(640, 600)

        icone = PASTA_DO_PROJETO / "lupa_cx" / "assets" / "logo.png"
        if icone.exists():
            self.logo = tk.PhotoImage(file=str(icone))
            r.iconphoto(True, self.logo)
            self.logo_pequeno = self.logo.subsample(4, 4)  # 256 px -> 64 px

        estilo = ttk.Style()
        estilo.theme_use("clam")
        estilo.configure("Principal.TButton", background=VERDE, foreground="white",
                         font=(FONTE, 10, "bold"), padding=(14, 8), borderwidth=0)
        estilo.map("Principal.TButton", background=[("active", VERDE_ESCURO), ("disabled", "#9aa5b1")])
        estilo.configure("Secundario.TButton", font=(FONTE, 10), padding=(10, 6))
        estilo.configure("TEntry", padding=6)
        estilo.configure("Horizontal.TProgressbar", background=VERDE, troughcolor="#e3e6eb")

        # Cabeçalho com logo
        topo = tk.Frame(r, bg=FUNDO)
        topo.pack(fill="x", padx=24, pady=(20, 8))
        if hasattr(self, "logo_pequeno"):
            tk.Label(topo, image=self.logo_pequeno, bg=FUNDO).pack(side="left", padx=(0, 14))
        titulos = tk.Frame(topo, bg=FUNDO)
        titulos.pack(side="left")
        tk.Label(titulos, text="Lupa CX", font=(FONTE, 22, "bold"), fg=VERDE, bg=FUNDO).pack(anchor="w")
        tk.Label(titulos, text="Auditoria de qualidade do atendimento com IA + plano de coaching GROW",
                 font=(FONTE, 10), fg=TEXTO_2, bg=FUNDO).pack(anchor="w")

        # Cartão 1: demonstração
        c1 = self._cartao("1. Ver uma demonstração",
                          "Roda com conversas fictícias e resultados de exemplo. Não precisa de chave.")
        self.botao_demo = ttk.Button(c1, text="▶  Rodar demonstração", style="Principal.TButton",
                                     command=self.rodar_demo)
        self.botao_demo.pack(anchor="w", pady=(8, 0))

        # Cartão 2: escolha da IA e chave da API
        c2 = self._cartao("2. IA e chave da API",
                          "Necessária só para auditar conversas novas. A chave fica salva no arquivo .env, neste computador.")
        linha = tk.Frame(c2, bg=CARTAO)
        linha.pack(fill="x", pady=(8, 0))
        provedor_atual = (os.getenv("LUPA_PROVEDOR") or PROVEDOR_PADRAO).lower()
        nome_atual = next((n for n, p in PROVEDORES.items() if p == provedor_atual), list(PROVEDORES)[0])
        self.escolha_ia = tk.StringVar(value=nome_atual)
        caixa = ttk.Combobox(linha, textvariable=self.escolha_ia, values=list(PROVEDORES),
                             state="readonly", width=34)
        caixa.pack(side="left")
        caixa.bind("<<ComboboxSelected>>", lambda _e: self._trocar_provedor())
        self.link_chave = tk.Label(linha, text="Pegar minha chave ↗", font=(FONTE, 9, "underline"),
                                   fg=VERDE, bg=CARTAO, cursor="hand2")
        self.link_chave.pack(side="left", padx=(12, 0))
        self.link_chave.bind("<Button-1>", lambda _e: webbrowser.open(LINK_DA_CHAVE[self.provedor]))
        linha = tk.Frame(c2, bg=CARTAO)
        linha.pack(fill="x", pady=(8, 0))
        self.campo_chave = ttk.Entry(linha, show="•")
        self.campo_chave.pack(side="left", fill="x", expand=True)
        ttk.Button(linha, text="Salvar chave", style="Secundario.TButton",
                   command=self.salvar_chave).pack(side="left", padx=(8, 0))
        self.status_chave = tk.Label(c2, font=(FONTE, 9), bg=CARTAO, fg=TEXTO_2)
        self.status_chave.pack(anchor="w", pady=(4, 0))

        # Cartão 3: auditar conversas
        c3 = self._cartao("3. Auditar minhas conversas",
                          "Arquivo CSV (uma linha por mensagem), arquivo TXT ou uma pasta com vários.")
        linha = tk.Frame(c3, bg=CARTAO)
        linha.pack(fill="x", pady=(8, 0))
        self.campo_entrada = ttk.Entry(linha)
        self.campo_entrada.insert(0, self._caminho_curto(ENTRADA_DEMO))
        self.campo_entrada.pack(side="left", fill="x", expand=True)
        ttk.Button(linha, text="Arquivo...", style="Secundario.TButton",
                   command=self.escolher_arquivo).pack(side="left", padx=(8, 0))
        ttk.Button(linha, text="Pasta...", style="Secundario.TButton",
                   command=self.escolher_pasta).pack(side="left", padx=(6, 0))
        linha2 = tk.Frame(c3, bg=CARTAO)
        linha2.pack(fill="x", pady=(10, 0))
        self.botao_auditar = ttk.Button(linha2, text="🔎  Auditar com IA", style="Principal.TButton",
                                        command=self.rodar_auditoria)
        self.botao_auditar.pack(side="left")
        ttk.Button(linha2, text="Editar critérios", style="Secundario.TButton",
                   command=self.abrir_criterios).pack(side="left", padx=(8, 0))

        # Progresso e log
        rodape = tk.Frame(r, bg=FUNDO)
        rodape.pack(fill="both", expand=True, padx=24, pady=(4, 18))
        barra = tk.Frame(rodape, bg=FUNDO)
        barra.pack(fill="x")
        self.progresso = ttk.Progressbar(barra, mode="indeterminate")
        self.progresso.pack(side="left", fill="x", expand=True)
        self.botao_abrir = ttk.Button(barra, text="Abrir relatório", style="Secundario.TButton",
                                      command=self.abrir_relatorio, state="disabled")
        self.botao_abrir.pack(side="left", padx=(10, 0))
        self.log = tk.Text(rodape, height=9, font=("Consolas", 9), bg="#1a1f25", fg="#dfe5ea",
                           relief="flat", padx=10, pady=8, state="disabled", wrap="word")
        self.log.pack(fill="both", expand=True, pady=(8, 0))
        self._escrever("Pronto. Comece pela demonstração ou escolha suas conversas.")

    def _cartao(self, titulo: str, descricao: str) -> tk.Frame:
        moldura = tk.Frame(self.raiz, bg=CARTAO, highlightbackground="#e3e6eb", highlightthickness=1)
        moldura.pack(fill="x", padx=24, pady=6)
        interno = tk.Frame(moldura, bg=CARTAO)
        interno.pack(fill="x", padx=16, pady=12)
        tk.Label(interno, text=titulo, font=(FONTE, 11, "bold"), fg=TEXTO, bg=CARTAO).pack(anchor="w")
        tk.Label(interno, text=descricao, font=(FONTE, 9), fg=TEXTO_2, bg=CARTAO,
                 wraplength=640, justify="left").pack(anchor="w")
        return interno

    # ------------------------------------------------------------------
    # Ações dos botões
    # ------------------------------------------------------------------
    def escolher_arquivo(self):
        caminho = filedialog.askopenfilename(
            title="Escolha as conversas",
            filetypes=[("Conversas", "*.csv *.txt"), ("Todos os arquivos", "*.*")],
        )
        if caminho:
            self.campo_entrada.delete(0, "end")
            self.campo_entrada.insert(0, caminho)

    def escolher_pasta(self):
        caminho = filedialog.askdirectory(title="Escolha a pasta com as conversas")
        if caminho:
            self.campo_entrada.delete(0, "end")
            self.campo_entrada.insert(0, caminho)

    def salvar_chave(self):
        chave = self.campo_chave.get().strip()
        if not chave:
            messagebox.showwarning("Lupa CX", "Cole a chave da API no campo antes de salvar.")
            return
        variavel = VARIAVEL_DA_CHAVE[self.provedor]
        ARQUIVO_ENV.touch(exist_ok=True)
        set_key(str(ARQUIVO_ENV), variavel, chave, quote_mode="never")
        os.environ[variavel] = chave
        self.campo_chave.delete(0, "end")
        self._atualizar_status_da_chave()
        self._escrever("Chave salva no arquivo .env (fica só neste computador).")

    def abrir_criterios(self):
        # Se ainda não existe uma cópia editável ao lado do programa, cria uma.
        editavel = PASTA_DO_USUARIO / "config" / "criterios.yaml"
        if not editavel.exists():
            editavel.parent.mkdir(parents=True, exist_ok=True)
            editavel.write_text(CRITERIOS_PADRAO.read_text(encoding="utf-8"), encoding="utf-8")
        os.startfile(editavel)  # abre no programa padrão (Bloco de Notas, VS Code...)

    def abrir_relatorio(self):
        if self.ultimo_relatorio:
            webbrowser.open(self.ultimo_relatorio.as_uri())

    def rodar_demo(self):
        self._iniciar(modo_demo=True)

    def rodar_auditoria(self):
        if not os.getenv(VARIAVEL_DA_CHAVE[self.provedor]):
            messagebox.showinfo(
                "Lupa CX",
                "Para auditar conversas novas, salve a chave da IA escolhida no passo 2.\n"
                "A do Gemini é gratuita: clique em \"Pegar minha chave\".\n\n"
                "Sem chave, use a demonstração.",
            )
            return
        self._iniciar(modo_demo=False)

    # ------------------------------------------------------------------
    # Execução em segundo plano
    # ------------------------------------------------------------------
    def _iniciar(self, modo_demo: bool):
        if self.rodando:
            return
        self.rodando = True
        self.botao_demo.state(["disabled"])
        self.botao_auditar.state(["disabled"])
        self.botao_abrir.state(["disabled"])
        self.progresso.config(mode="indeterminate", value=0)
        self.progresso.start(12)
        self._limpar_log()
        if modo_demo:
            entrada = ENTRADA_DEMO
        else:
            # Caminho relativo (ex.: dados\conversas.csv) é lido a partir da pasta do programa.
            entrada = Path(self.campo_entrada.get().strip().strip('"'))
            if not entrada.is_absolute():
                entrada = PASTA_DO_USUARIO / entrada
        threading.Thread(
            target=self._trabalho, args=(modo_demo, entrada, self.provedor), daemon=True
        ).start()

    def _trabalho(self, modo_demo: bool, entrada, provedor: str):
        """Roda fora da janela. Só conversa com ela pela fila."""
        log = lambda texto: self.fila.put(("log", texto))
        saida = PASTA_DO_USUARIO / "saida" / ("demo" if modo_demo else "auditoria")
        try:
            if modo_demo:
                avaliador = AvaliadorDemo(RESULTADOS_DEMO)
            else:
                avaliador = criar_avaliador(carregar_criterios(CRITERIOS_PADRAO), provedor, log=log)
            caminho = executar(entrada, CRITERIOS_PADRAO, saida, avaliador, log=log)
            self.fila.put(("fim", caminho))
        except (ErroDeEntrada, ErroDeConfiguracao, ErroDoAvaliador) as erro:
            self.fila.put(("erro", str(erro)))
        except Exception as erro:  # qualquer outro problema: mostra em vez de fechar
            self.fila.put(("erro", f"Erro inesperado: {erro!r}"))

    def _ler_fila(self):
        try:
            while True:
                tipo, dado = self.fila.get_nowait()
                if tipo == "log":
                    self._escrever(dado)
                elif tipo == "fim":
                    self._terminar()
                    self.progresso.config(mode="determinate", value=100)
                    self.ultimo_relatorio = Path(dado)
                    self.botao_abrir.state(["!disabled"])
                    self._escrever(f"\nPronto! Relatório salvo em: {self._caminho_curto(dado)}")
                    webbrowser.open(Path(dado).as_uri())
                elif tipo == "erro":
                    self._terminar()
                    self._escrever(f"\nErro: {dado}")
                    messagebox.showerror("Lupa CX", dado)
        except queue.Empty:
            pass
        self.raiz.after(100, self._ler_fila)

    def _terminar(self):
        self.rodando = False
        self.progresso.stop()
        self.botao_demo.state(["!disabled"])
        self.botao_auditar.state(["!disabled"])

    # ------------------------------------------------------------------
    # Utilidades
    # ------------------------------------------------------------------
    @property
    def provedor(self) -> str:
        return PROVEDORES[self.escolha_ia.get()]

    def _trocar_provedor(self):
        """Salva a IA escolhida no .env, para a próxima vez abrir já com ela."""
        ARQUIVO_ENV.touch(exist_ok=True)
        set_key(str(ARQUIVO_ENV), "LUPA_PROVEDOR", self.provedor, quote_mode="never")
        os.environ["LUPA_PROVEDOR"] = self.provedor
        self._atualizar_status_da_chave()

    def _atualizar_status_da_chave(self):
        nome = "Gemini" if self.provedor == "gemini" else "Claude"
        if os.getenv(VARIAVEL_DA_CHAVE[self.provedor]):
            self.status_chave.config(text=f"✓ Chave do {nome} configurada", fg=VERDE)
        else:
            self.status_chave.config(text=f"Nenhuma chave do {nome} salva ainda.", fg=TEXTO_2)

    @staticmethod
    def _caminho_curto(caminho) -> str:
        """Mostra o caminho a partir da pasta do programa, quando possível."""
        try:
            return str(Path(caminho).resolve().relative_to(PASTA_DO_USUARIO))
        except ValueError:
            return str(caminho)

    def _escrever(self, texto: str):
        self.log.config(state="normal")
        self.log.insert("end", texto + "\n")
        self.log.see("end")
        self.log.config(state="disabled")

    def _limpar_log(self):
        self.log.config(state="normal")
        self.log.delete("1.0", "end")
        self.log.config(state="disabled")


def abrir_janela():
    # Deixa a janela nítida em telas com zoom do Windows (125%, 150%...).
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    raiz = tk.Tk()
    JanelaLupa(raiz)
    raiz.mainloop()


if __name__ == "__main__":
    abrir_janela()
