# -*- coding: utf-8 -*-
"""
delta_app.py  -  DELTA 1.0 (aplicativo de desktop)

  python delta_app.py                 abre a janela
  pythonw delta_app.py --minimizado   inicia escondido na bandeja (usado no início do Windows)
"""

import os
import random
import re
import sys
import math
import queue
import socket
import threading
import webbrowser
import subprocess
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, filedialog
from pathlib import Path

BASE = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent

# Com pythonw / exe sem console não existe stdout: manda tudo para delta.log
if sys.stdout is None or sys.stderr is None:
    _log = open(BASE / "delta.log", "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = _log

os.chdir(BASE)

import delta_core as core  # noqa: E402

PORTA = 47661               # trava para não abrir duas cópias
_SEM_JANELA = 0x08000000

# ------------------------------------------------------------
# Visual
# ------------------------------------------------------------
THEMES = {"Verde Delta": "#1eff8e", "Verde Matrix": "#00ff41", "Ciano": "#22d3ee",
          "Âmbar": "#ffb703", "Violeta": "#a78bfa", "Rosa": "#f472b6"}


def _mix(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


ACC = THEMES.get(core.CFG.get("tema", "Verde Delta"), THEMES["Verde Delta"])
_K = "#000000"
BG, PANEL = _mix(ACC, _K, 0.965), _mix(ACC, _K, 0.94)
CARD, CARD2, HOVER = _mix(ACC, _K, 0.90), _mix(ACC, _K, 0.85), _mix(ACC, _K, 0.72)
TXT, MUTED = _mix(ACC, "#ffffff", 0.90), _mix(ACC, _K, 0.42)
PRIMARIO, PRIMARIO_H = _mix(ACC, _K, 0.62), _mix(ACC, _K, 0.45)
OK, WARN, BAD = "#b8ff6a", "#ffc247", "#ff5d6c"
MONO = "Consolas"

CORES = {"carregando": "#6b8f7a", "ocioso": ACC, "conversa": OK, "ouvindo": "#2dffd0",
         "pensando": WARN, "falando": "#6cf0ff", "mudo": "#5f6f66", "erro": BAD}
TEXTOS = {"carregando": "INICIALIZANDO", "ocioso": "EM ESPERA", "conversa": "ESCUTANDO",
          "ouvindo": "CAPTANDO VOZ", "pensando": "PROCESSANDO", "falando": "TRANSMITINDO",
          "mudo": "MIC DESLIGADO", "erro": "FALHA (veja o delta.log)"}

VOZES = ["pt-BR-AntonioNeural", "pt-BR-FranciscaNeural", "pt-BR-ThalitaMultilingualNeural"]
VOZ_ROTULO = {"pt-BR-AntonioNeural": "Antônio — masculina, grave",
              "pt-BR-FranciscaNeural": "Francisca — feminina, calma",
              "pt-BR-ThalitaMultilingualNeural": "Thalita — feminina, jovem"}
WHISPER_ROTULO = {"tiny": "Rápido (menos preciso)", "base": "Leve",
                  "small": "Equilibrado (recomendado)", "medium": "Preciso (mais lento)"}
THEME_ROTULO = {k: f"{k}  ●" for k in THEMES}
ESTILO_DESC = {
    "Operador tático (padrão Delta)": "Copiloto calmo e competente: confirma, executa e reporta em poucas "
                                      "palavras, com humor seco.",
    "Parceiro descontraído": "Papo reto e informal, brinca de leve, comemora com você e acompanha o seu tom.",
    "Direto e técnico": "Objetivo e sem rodeios: resolve, explica o essencial e só detalha se você pedir.",
    "Mordomo sofisticado": "Elegante e leal, com ironia fina: antecipa o que você precisa e tem opinião.",
    "Personalizada": "Você escreve abaixo, com as suas palavras, quem o Delta deve ser.",
}
ESTILO_ROTULO = dict(ESTILO_DESC)
RESPOSTA_ROTULO = {
    "auto": "Automático — fala se você falou, escreve se você escreveu",
    "voz": "Sempre por voz — ele fala tudo em voz alta",
    "texto": "Sempre por texto — só aparece na tela, sem falar",
}
CONFIRM_DESC = {
    "leves": "apagar arquivos, rodar comandos, mandar mensagem — o resto ele faz direto",
    "todas": "criar arquivo, editar, mover, abrir programa: ele pergunta em tudo",
    "nenhuma": "executa tudo sem interromper (o registro de ações continua guardando tudo)",
}
CONFIRM_ROTULO = {
    "leves": "Só no que não tem volta (recomendado)",
    "todas": "Em tudo que muda alguma coisa",
    "nenhuma": "Nunca perguntar — executa direto",
}
MODOS = ["cauteloso", "equilibrado", "total"]
MODO_COR = {"cauteloso": ("#0b3d22", "#0f5a31"), "equilibrado": (CARD2, HOVER), "total": ("#5a2a05", "#7a3a08")}
MODO_ROTULO = {"cauteloso": "🛡 Cuidadoso",
               "equilibrado": "🛡 Equilibrado",
               "total": "⚠ Total (sem avisos)"}
MODO_DESC = {"cauteloso": "O Delta pergunta antes de mexer em arquivos, apagar ou executar programas.",
             "equilibrado": "O Delta pergunta só para apagar ou executar programas; o resto ele faz (e dá para "
                            "desfazer).",
             "total": "O Delta não pergunta nada. Use só quando confiar totalmente nele."}


def _icone_pil(tam=64):
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (tam, tam), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    verde = (30, 255, 142, 255)
    w = max(2, tam // 18)
    d.rounded_rectangle((1, 1, tam - 2, tam - 2), radius=tam * 0.18, fill=(3, 10, 6, 255), outline=verde, width=w)
    cx, cy = tam / 2, tam / 2 + tam * 0.05

    def tri(r):
        return [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))) for a in (-90, 30, 150)]

    t = tri(tam * 0.31)
    d.line(t + [t[0]], fill=verde, width=max(2, tam // 14), joint="curve")
    d.polygon(tri(tam * 0.11), fill=verde)
    return img


def _garantir_ico():
    ico = BASE / "delta.ico"
    if not ico.exists():
        try:
            _icone_pil(256).save(ico, format="ICO",
                                 sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
        except Exception as e:
            print(f"(não consegui gerar o .ico: {e})")
            return None
    return ico


# ------------------------------------------------------------
# Atalhos do Windows (início automático, Área de Trabalho, Menu Iniciar)
# ------------------------------------------------------------

def _esc(s):
    return str(s).replace("'", "''")


def _alvo_args(minimizado):
    if getattr(sys, "frozen", False):
        return sys.executable, ("--minimizado" if minimizado else "")
    pyw = Path(sys.executable).with_name("pythonw.exe")
    alvo = str(pyw if pyw.exists() else sys.executable)
    args = f'"{Path(__file__).resolve()}"' + (" --minimizado" if minimizado else "")
    return alvo, args


def _atalho_inicio():
    return (Path(os.environ.get("APPDATA", "")) /
            "Microsoft/Windows/Start Menu/Programs/Startup/Delta.lnk")


def autostart_ativo():
    return _atalho_inicio().exists()


def _ps(script):
    return subprocess.run(["powershell", "-NoProfile", "-Command", script],
                          capture_output=True, creationflags=_SEM_JANELA)


def autostart_definir(ligar):
    lnk = _atalho_inicio()
    if not ligar:
        lnk.unlink(missing_ok=True)
        return
    alvo, args = _alvo_args(True)
    ico = _garantir_ico()
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%s');"
          "$s.TargetPath='%s';$s.Arguments='%s';$s.WorkingDirectory='%s';%s$s.Save()"
          % (_esc(lnk), _esc(alvo), _esc(args), _esc(BASE),
             ("$s.IconLocation='%s';" % _esc(ico)) if ico else ""))
    _ps(ps)


def criar_atalhos():
    """Cria 'Delta' na Área de Trabalho e no Menu Iniciar (vira um app de verdade)."""
    alvo, args = _alvo_args(False)
    ico = _garantir_ico()
    ps = ("$w=New-Object -ComObject WScript.Shell;"
          "foreach($pasta in @([Environment]::GetFolderPath('Desktop'),[Environment]::GetFolderPath('Programs'))){"
          "Remove-Item (Join-Path $pasta 'Jarvis.lnk') -ErrorAction SilentlyContinue;"
          "$s=$w.CreateShortcut((Join-Path $pasta 'Delta.lnk'));"
          "$s.TargetPath='%s';$s.Arguments='%s';$s.WorkingDirectory='%s';%s"
          "$s.Description='Delta - assistente pessoal';$s.Save()}"
          % (_esc(alvo), _esc(args), _esc(BASE),
             ("$s.IconLocation='%s';" % _esc(ico)) if ico else ""))
    return _ps(ps).returncode == 0


# ------------------------------------------------------------
# Instância única
# ------------------------------------------------------------

def _travar_instancia():
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", PORTA))
        s.listen(2)
        return s
    except OSError:
        return None


def _avisar_instancia_existente():
    """Já existe um Delta aberto: pede para ele aparecer (senão o clique parecia não fazer nada)."""
    try:
        with socket.create_connection(("127.0.0.1", PORTA), timeout=2):
            pass
        return True
    except OSError:
        return False


def _mostrar_instancia_existente():
    """Se outro Delta está rodando mas sem janela (na bandeja), traz a janela de volta."""
    try:
        import ctypes
        u = ctypes.windll.user32
        achou = []
        def visitar(hwnd, _):
            if not u.IsWindowVisible(hwnd):
                return True
            n = u.GetWindowTextLengthW(hwnd)
            if not n:
                return True
            buf = ctypes.create_unicode_buffer(n + 1)
            u.GetWindowTextW(hwnd, buf, n + 1)
            if buf.value.startswith("Delta"):
                achou.append(hwnd)
            return True
        u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)(visitar), 0)
        if achou:
            h = achou[0]
            u.ShowWindow(h, 9)          # SW_RESTORE
            u.SetForegroundWindow(h)
            return True
    except Exception:
        pass
    return False


# ------------------------------------------------------------
# Ponte core -> interface (thread-safe, via fila)
# ------------------------------------------------------------

class Ponte:
    def __init__(self, q):
        self.q = q

    def estado(self, e): self.q.put(("estado", e))
    def log(self, quem, texto): self.q.put(("log", quem, texto))
    def nivel(self, v): self.q.put(("nivel", v))
    def sair(self): self.q.put(("cmd", "sair"))
    def notificar(self, titulo, texto): self.q.put(("notif", titulo, texto))

    def dialogo(self, pergunta):
        """Confirmação em janela (usada quando o comando foi digitado)."""
        ev, res = threading.Event(), {}
        self.q.put(("dialogo", pergunta, ev, res))
        ev.wait(120)
        return bool(res.get("ok", False))


# ------------------------------------------------------------
# Componentes
# ------------------------------------------------------------

class Botao(tk.Canvas):
    """Botão arredondado com hover."""

    def __init__(self, pai, texto, comando, cor=CARD2, hover=HOVER, fg=TXT,
                 altura=40, largura=120, raio=12, fonte=("Segoe UI", 10, "bold")):
        super().__init__(pai, width=largura, height=altura, bg=pai.cget("bg"),
                         highlightthickness=0, bd=0, cursor="hand2")
        self.texto, self.comando = texto, comando
        self.cor, self.cor_hover, self.fg = cor, hover, fg
        self.raio, self.fonte, self.altura, self.largura = raio, fonte, altura, largura
        self._atual = cor
        self.bind("<Configure>", lambda e: self._desenhar())
        self.bind("<Enter>", lambda e: self._pintar(self.cor_hover))
        self.bind("<Leave>", lambda e: self._pintar(self.cor))
        self.bind("<ButtonRelease-1>", self._clicou)
        self._desenhar()

    def _clicou(self, e):
        if 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height():
            self.comando()

    def _pintar(self, cor):
        self._atual = cor
        self._hover = cor == self.cor_hover
        self._desenhar()

    def _desenhar(self):
        self.delete("all")
        w = max(self.winfo_width(), self.largura)
        h = max(self.winfo_height(), self.altura)
        ch = max(4, min(self.raio, h // 3))                    # tamanho do corte nas pontas
        x1, y1, x2, y2 = 1, 1, w - 1, h - 1
        pts = [x1 + ch, y1, x2, y1, x2, y2 - ch, x2 - ch, y2, x1, y2, x1, y1 + ch]
        borda = ACC if getattr(self, "_hover", False) else _mix(ACC, BG, 0.62)
        self.create_polygon(pts, fill=self._atual, outline=borda, width=1)
        self.create_text(w // 2, h // 2, text=self.texto, fill=self.fg, font=self.fonte)

    def definir(self, texto=None, cor=None, hover=None):
        if texto is not None:
            self.texto = texto
        if cor is not None:
            self.cor = cor
            self._atual = cor
        if hover is not None:
            self.cor_hover = hover
        self._desenhar()


class BotaoGlitch(Botao):
    """Botão com glitch: falhas de cor, tremida e texto trocado por um instante ao clicar."""

    GLITCHES = ["CONCLUIR", "C O N C L U I R", "CONCLU1R", "CONCLUIR_", "C̷O̷N̷C̷L̷U̷I̷R̷",
                "CONCLUIR?", "CONCLUIR▌", "CONCLUIR//", "ERRO_", "SINCRONIZANDO..."]

    def __init__(self, pai, texto, comando, cor=PRIMARIO, hover=PRIMARIO_H, fg=TXT,
                 altura=40, largura=120, raio=8, fonte=(MONO, 10, "bold")):
        super().__init__(pai, texto, comando, cor, hover, fg, altura, largura, raio, fonte)
        self._original = texto
        self._tocando = False

    def _clicou(self, e):
        if not (0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height()):
            return
        if not self._tocando:
            self._tremida(0)
            self._texto_falho(0)
        self.comando()

    def _tremida(self, i):
        """Pequena trepidação do botão."""
        if i >= 6:
            self.place_forget() if False else None
            try:
                self.configure(bd=0)
            except tk.TclError:
                return
            self._redesenhar_base()
            return
        dx = (-2, 2, -1, 1, 0)[i % 5]
        try:
            self.move("all", dx, 0)
            self.after(35, lambda: self._tremida(i + 1))
        except tk.TclError:
            pass

    def _redesenhar_base(self):
        try:
            self._desenhar()
        except tk.TclError:
            pass

    def _texto_falho(self, i):
        """Troca o rótulo por fragmentos de erro e volta ao normal."""
        if self._tocando or i > 7:
            self.texto = self._original
            self._desenhar()
            return
        try:
            self.texto = self.GLITCHES[i % len(self.GLITCHES)]
            self._desenhar()
            self.after(70, lambda: self._texto_falho(i + 1))
        except tk.TclError:
            pass

    def _desenhar(self):
        super()._desenhar()
        # listras de falha (scanlines) sobre o botão
        try:
            w = max(self.winfo_width(), self.largura)
            h = max(self.winfo_height(), self.altura)
            for y in range(3, h - 2, 7):
                self.create_line(2, y, w - 2, y, fill=_mix(self._atual, BG, 0.55))
        except tk.TclError:
            pass


class PainelGlitch(tk.Canvas):
    """Painel de tarefas com aparência de terminal instável: listras, ruído e linha piscando."""

    def __init__(self, pai, altura=300, largura=600):
        super().__init__(pai, height=altura, bg=CARD, highlightthickness=0, bd=0)
        self._ligado = True
        self.bind("<Configure>", lambda e: self._ruido())
        self.after(300, self._ciclo)

    def _ruido(self):
        """Desenha as listras/scanlines e umas falhas de pixel."""
        try:
            self.delete("ruido")
            w, h = self.winfo_width(), self.winfo_height()
            for y in range(2, h, 4):
                self.create_line(0, y, w, y, fill=_mix(CARD, BG, 0.55), tags="ruido")
            for _ in range(12):
                x = random.randint(0, max(1, w - 40))
                y = random.randint(0, max(1, h - 4))
                self.create_rectangle(x, y, x + random.randint(6, 40), y + 2,
                                      fill=_mix(ACC, CARD, 0.35), outline="", tags="ruido")
            self.tag_lower("ruido")
        except tk.TclError:
            pass

    def _ciclo(self):
        if not self._ligado:
            return
        try:
            self._ruido()
            self.after(random.choice([900, 1400, 2100]), self._ciclo)
        except tk.TclError:
            pass


def _estilizar_menu(om):
    om.config(bg=CARD2, fg=TXT, activebackground=HOVER, activeforeground=TXT,
              highlightthickness=0, bd=0, relief="flat", anchor="w")
    om["menu"].config(bg=CARD2, fg=TXT, activebackground=HOVER, activeforeground=TXT, bd=0)


def _entrada(pai, var=None, largura=34, show=None):
    return tk.Entry(pai, textvariable=var, width=largura, bg=CARD2, fg=TXT, insertbackground=TXT,
                    bd=0, relief="flat", highlightthickness=1, highlightbackground=CARD2,
                    highlightcolor=ACC, show=show or "", font=("Segoe UI", 10))


def _rotulo(pai, texto, **kw):
    return tk.Label(pai, text=texto, bg=pai.cget("bg"), fg=kw.pop("fg", MUTED),
                    font=kw.pop("font", ("Segoe UI", 9)), anchor="w", **kw)


def _check(pai, texto, var, **kw):
    kw.setdefault("font", ("Segoe UI", 9))
    return tk.Checkbutton(pai, text=texto, variable=var, bg=pai.cget("bg"), fg=TXT, selectcolor=CARD, bd=0,
                          activebackground=pai.cget("bg"), activeforeground=TXT, anchor="w", **kw)


def _caixa(pai, texto, altura=3, largura=50, fonte=("Consolas", 9)):
    t = tk.Text(pai, width=largura, height=altura, bg=CARD2, fg=TXT, insertbackground=TXT, bd=0, relief="flat",
                highlightthickness=1, highlightbackground=CARD2, highlightcolor=ACC, font=fonte, wrap="word",
                padx=8, pady=6)
    t.insert("1.0", texto)
    return t


def _bloquear(caixa, travar=True):
    """Deixa o texto visível e fácil de ler, mesmo quando não pode ser editado."""
    caixa.config(state="disabled" if travar else "normal")


# ------------------------------------------------------------
# Configurações (com abas)
# ------------------------------------------------------------

class Configuracoes(tk.Toplevel):
    ABAS = ["IA e personalidade", "Jeito", "Provedores", "Voz e áudio", "Mente", "Geral", "Integrações",
            "Segurança"]

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Configurações - Delta")
        self.configure(bg=PANEL)
        self.transient(app)
        self.resizable(False, False)
        cfg = core.CFG

        self.v_chaves = {p: tk.StringVar(value=core._chave(p) if p == "groq" else (cfg.get("chaves_ia") or {}).get(p, ""))
                         for p in core.PROVEDORES}
        self.v_modelos = {p: tk.StringVar(value=(cfg.get("groq_model", "") if p == "groq"
                                                 else (cfg.get("modelos_ia") or {}).get(p, "")))
                          for p in core.PROVEDORES}
        self.v_prov = tk.StringVar(value=cfg.get("provedor", "auto"))
        self.v_omodel = tk.StringVar(value=cfg.get("ollama_model", ""))
        self.v_preset = tk.StringVar(value=cfg.get("persona_preset") if cfg.get("persona_preset") in core.PERSONAS else core.PERSONA_PADRAO)
        self.v_trat = tk.StringVar(value=cfg.get("tratamento", "senhor"))
        self.v_temp = tk.DoubleVar(value=float(cfg.get("temperatura", 0.5)))
        self.v_lembrar = tk.BooleanVar(value=bool(cfg.get("lembrar_conversa", True)))
        self.v_voz = tk.StringVar(value=cfg.get("voz", VOZES[0]))
        self.v_whisper = tk.StringVar(value=cfg.get("modelo_whisper", "small"))
        self.v_limiar = tk.DoubleVar(value=float(cfg.get("limiar_silencio", 0.012)))
        self.v_frases = tk.IntVar(value=int(cfg.get("fala_max_frases", 4)))
        self.v_conversa = tk.IntVar(value=int(cfg.get("segundos_modo_conversa", 15)))
        self.v_exigir = tk.BooleanVar(value=bool(cfg.get("exigir_ativacao", True)))
        self.v_cidade = tk.StringVar(value=cfg.get("cidade_padrao", ""))
        self.v_hk_falar = tk.StringVar(value=cfg.get("hotkey_falar", "ctrl+alt+d"))
        self.v_hk_parar = tk.StringVar(value=cfg.get("hotkey_parar", "ctrl+alt+s"))
        self.v_tema = tk.StringVar(value=cfg.get("tema", "Verde Delta"))
        self.v_saudacao = tk.BooleanVar(value=bool(cfg.get("saudacao_ao_iniciar", True)))
        self.v_enter = tk.BooleanVar(value=bool(cfg.get("whatsapp_auto_enter", True)))
        self.v_espera = tk.IntVar(value=int(cfg.get("espera_envio_segundos", 6)))
        self.v_modo = tk.StringVar(value=cfg.get("modo_permissao", "equilibrado"))
        self.v_silencio = tk.DoubleVar(value=float(cfg.get("silencio_para_falar", 0.8)))
        self.v_interromper = tk.BooleanVar(value=bool(cfg.get("interromper_falando", True)))
        self.v_sons = tk.BooleanVar(value=bool(cfg.get("sons", True)))
        self.v_resposta = tk.StringVar(value=cfg.get("modo_resposta", "auto"))
        self.v_confirm = tk.StringVar(value=cfg.get("confirmacoes", "leves"))
        self.v_agenda = tk.BooleanVar(value=bool(cfg.get("aviso_agenda", True)))
        self.v_bateria = tk.BooleanVar(value=bool(cfg.get("aviso_bateria", True)))
        self.v_tracos = {k: tk.BooleanVar(value=(k in core._traços_ativos())) for k in core.TRACOS}

        self.mics = core.listar_microfones()
        rotulos = [r for _, r in self.mics] or ["(padrão do Windows)"]
        atual = next((r for i, r in self.mics if i == cfg.get("microfone")), rotulos[0])
        self.v_mic = tk.StringVar(value=atual)

        # barra de abas
        barra = tk.Frame(self, bg=PANEL)
        barra.pack(fill="x", padx=14, pady=(14, 6))
        self.botoes_abas, self.abas = [], []
        for i, nome in enumerate(self.ABAS):
            b = Botao(barra, nome, lambda k=i: self._aba(k), altura=32, largura=96, raio=10,
                      fonte=("Segoe UI", 8, "bold"))
            b.pack(side="left", padx=(0, 5))
            self.botoes_abas.append(b)
        corpo = tk.Frame(self, bg=PANEL, width=700, height=470)
        corpo.pack(fill="both", expand=True, padx=18)
        corpo.pack_propagate(False)
        for _ in self.ABAS:
            self.abas.append(tk.Frame(corpo, bg=PANEL))

        self._aba_ia(self.abas[0])
        self._aba_jeito(self.abas[1])
        self._aba_prov(self.abas[2])
        self._aba_voz(self.abas[3], rotulos)
        self._aba_mente(self.abas[4])
        self._aba_geral(self.abas[5])
        self._aba_integ(self.abas[6])
        self._aba_seg(self.abas[7])

        rodape = tk.Frame(self, bg=PANEL)
        rodape.pack(fill="x", padx=18, pady=(8, 16))
        Botao(rodape, "Salvar", self.salvar, cor=PRIMARIO, hover=PRIMARIO_H, largura=110).pack(side="right")
        Botao(rodape, "Cancelar", self.destroy, largura=100).pack(side="right", padx=8)

        self._aba(0)
        self.update_idletasks()
        self.geometry("+%d+%d" % (app.winfo_x() + 60, app.winfo_y() + 30))
        try:
            self.wait_visibility()
            self.grab_set()
        except tk.TclError:
            pass

    # ---- utilidades de layout
    def _aba(self, k):
        for f in self.abas:
            f.pack_forget()
        self.abas[k].pack(fill="both", expand=True)
        for i, b in enumerate(self.botoes_abas):
            b.definir(cor=PRIMARIO if i == k else CARD2, hover=PRIMARIO_H if i == k else HOVER)

    @staticmethod
    def _linha(pai, rotulo, widget_fn, larg=20):
        f = tk.Frame(pai, bg=PANEL)
        f.pack(fill="x", pady=3)
        _rotulo(f, rotulo, width=larg).pack(side="left")
        w = widget_fn(f)
        w.pack(side="left", fill="x", expand=True)
        return w

    @staticmethod
    def _menu(var, valores, rotulos=None):
        """rotulos: {valor: texto mostrado}. O valor salvo continua sendo o técnico."""
        def fabrica(f):
            om = tk.OptionMenu(f, var, *valores)
            _estilizar_menu(om)
            if rotulos:
                menu = om["menu"]
                menu.delete(0, "end")
                for v in valores:
                    menu.add_command(label=rotulos.get(v, v), command=lambda v=v: var.set(v))
            return om
        return fabrica

    @staticmethod
    def _spin(var, de, ate, larg=6):
        return lambda f: tk.Spinbox(f, from_=de, to=ate, textvariable=var, width=larg, bg=CARD2, fg=TXT, bd=0,
                                    buttonbackground=CARD2, insertbackground=TXT, highlightthickness=0)

    def _titulo(self, pai, texto):
        tk.Label(pai, text=texto, bg=PANEL, fg=ACC, font=("Segoe UI", 11, "bold"),
                 anchor="w").pack(fill="x", pady=(10, 2))

    # ---- abas
    def _aba_ia(self, f):
        self._titulo(f, "Cérebro (IA)")
        self._linha(f, "Usar", self._menu(self.v_prov, ["auto", "ollama"] + list(core.PROVEDORES)))
        self._linha(f, "Modelo Ollama", lambda p: _entrada(p, self.v_omodel, 24))

        self._titulo(f, "Personalidade")
        self._linha(f, "Estilo", self._menu(self.v_preset, list(core.PERSONAS), ESTILO_ROTULO))
        self._rot_estilo = _rotulo(f, "", wraplength=600, justify="left", fg=ACC, font=("Segoe UI", 8))
        self._rot_estilo.pack(fill="x", pady=(0, 4))
        self._linha(f, "Como te chamar", lambda p: _entrada(p, self.v_trat, 20))
        _rotulo(f, "Como o Delta te chama: senhor, você, chefe, pelo seu nome...",
                font=("Segoe UI", 8)).pack(fill="x")
        _rotulo(f, "O que o Delta é para você (o texto abaixo vira a personalidade dele):",
                font=("Segoe UI", 9, "bold"), fg=TXT).pack(fill="x", pady=(8, 2))
        self.t_persona = _caixa(f, "", altura=6, largura=62, fonte=("Segoe UI", 9))
        self.t_persona.pack(fill="x", pady=(2, 2))
        self.lbl_persona = _rotulo(f, "", font=("Segoe UI", 8))
        self.lbl_persona.pack(fill="x")
        fl0 = tk.Frame(f, bg=PANEL)
        fl0.pack(fill="x", pady=3)
        _rotulo(fl0, "Tamanho da resposta", width=20).pack(side="left")
        self.v_maxtok = tk.IntVar(value=int(core.CFG.get("max_tokens", 3000)))
        tk.Spinbox(fl0, from_=300, to=8000, increment=100, textvariable=self.v_maxtok, width=7, bg=CARD2,
                   fg=TXT, bd=0, buttonbackground=CARD2, insertbackground=TXT,
                   highlightthickness=0).pack(side="left")
        _rotulo(fl0, "  (quanto a IA pode escrever; 3000 já permite respostas longas)",
                font=("Segoe UI", 8)).pack(side="left")
        fl = tk.Frame(f, bg=PANEL)
        fl.pack(fill="x", pady=3)
        _rotulo(fl, "Criatividade", width=20).pack(side="left")
        tk.Scale(fl, from_=0.0, to=1.2, resolution=0.1, orient="horizontal", variable=self.v_temp, length=200,
                 bg=PANEL, fg=TXT, troughcolor=CARD2, highlightthickness=0, bd=0,
                 activebackground=ACC).pack(side="left")
        _check(f, "Lembrar a conversa entre aberturas do programa", self.v_lembrar).pack(fill="x")
        self.v_preset.trace_add("write", lambda *a: self._sync_persona())
        self._sync_persona()

    def _sync_persona(self):
        nome = self.v_preset.get()
        personalizada = (nome == "Personalizada")
        self.t_persona.config(state="normal")
        self.t_persona.delete("1.0", "end")
        if personalizada:
            texto = core.CFG.get("persona_texto", "").strip()
            if not texto:
                texto = core.PERSONAS.get(core.PERSONA_PADRAO, "")
            self.t_persona.insert("1.0", texto)
            self.lbl_persona.config(
                text="Escreva aqui, do seu jeito, quem o Delta deve ser: como fala com você, o que evita, o "
                     "que prioriza.", fg=ACC)
        else:
            self.t_persona.insert("1.0", core.PERSONAS.get(nome, ""))
            self.t_persona.config(state="disabled")
            self.lbl_persona.config(
                text="Texto do estilo escolhido (só leitura). Para escrever o seu, escolha \"Personalizada\" "
                     "no campo Estilo.", fg=MUTED)
        self._rot_estilo.config(text=ESTILO_DESC.get(nome, ""))

    def _aba_jeito(self, f):
        self._titulo(f, "Como ele responde")
        self._linha(f, "Resposta", self._menu(self.v_resposta, ["auto", "voz", "texto"], RESPOSTA_ROTULO))
        _rotulo(f, "No automático ele segue o seu jeito de falar: você fala, ele fala; você escreve, ele "
                   "escreve. É o que deixa a conversa natural.", wraplength=600, justify="left",
                font=("Segoe UI", 8)).pack(fill="x")
        _rotulo(f, "Dica: se quiser só ler a resposta sem ouvir, é só digitar em vez de falar.",
                wraplength=600, justify="left", fg=ACC, font=("Segoe UI", 8)).pack(fill="x", pady=(2, 0))

        self._titulo(f, "Confirmações")
        self._linha(f, "Perguntar antes de", self._menu(self.v_confirm, ["leves", "todas", "nenhuma"],
                                                        CONFIRM_ROTULO))
        for k in ("leves", "todas", "nenhuma"):
            _rotulo(f, f"• {CONFIRM_ROTULO[k]}: {CONFIRM_DESC[k]}", wraplength=600, justify="left",
                    font=("Segoe UI", 8)).pack(fill="x", pady=1)
        _rotulo(f, "O modo de permissão da aba Segurança continua valendo por cima disto.",
                wraplength=600, justify="left", fg=MUTED, font=("Segoe UI", 8)).pack(fill="x", pady=(6, 0))

        self._titulo(f, "Ritmo")
        _rotulo(f, "Ele já não repete confirmação a cada passo: executa a tarefa inteira e conta o resultado "
                   "no fim. O que não tem volta (apagar, rodar comando, mandar mensagem) ainda pede um sim.",
                wraplength=600, justify="left", font=("Segoe UI", 9)).pack(fill="x")

    def _aba_prov(self, f):
        self._titulo(f, "IAs gratuitas (cole uma chave de cada uma que quiser)")
        _rotulo(f, "Quando uma atinge o limite, o Delta passa sozinho para a próxima. Quanto mais chaves, "
                   "mais conversa por dia. Modelo em branco = automático.", wraplength=600, justify="left",
                font=("Segoe UI", 8)).pack(fill="x", pady=(0, 4))
        for prov, info in core.PROVEDORES.items():
            linha = tk.Frame(f, bg=PANEL)
            linha.pack(fill="x", pady=3)
            _rotulo(linha, info["rotulo"], width=11, fg=TXT, font=("Segoe UI", 9, "bold")).pack(side="left")
            _entrada(linha, self.v_chaves[prov], 30, show="•").pack(side="left", padx=(0, 6))
            _entrada(linha, self.v_modelos[prov], 18).pack(side="left")
            _rotulo(f, "     chave em: " + info["site"], font=("Segoe UI", 8)).pack(fill="x")
        _rotulo(f, "Sem limite nenhum: instale o Ollama (ollama.com) e deixe em 'Usar: auto' como reserva. "
                   "Roda no seu PC, então depende dele.", wraplength=600, justify="left", fg=WARN,
                font=("Segoe UI", 8)).pack(fill="x", pady=(8, 4))
        linha_btn = tk.Frame(f, bg=PANEL)
        linha_btn.pack(anchor="w", pady=(2, 0))
        Botao(linha_btn, "Salvar chaves e testar agora", self._testar_ias, largura=240,
              altura=34).pack(side="left")
        Botao(linha_btn, "Passo a passo da chave (tela de boas-vindas)", lambda: BoasVindas(self.app),
              largura=300, altura=34).pack(side="left", padx=8)

    def _chaves_dict(self):
        return {
            "groq_api_key": self.v_chaves["groq"].get().strip(),
            "groq_model": self.v_modelos["groq"].get().strip(),
            "chaves_ia": {p: v.get().strip() for p, v in self.v_chaves.items() if p != "groq" and v.get().strip()},
            "modelos_ia": {p: v.get().strip() for p, v in self.v_modelos.items() if p != "groq" and v.get().strip()},
        }

    def _testar_ias(self):
        core.salvar_config(self._chaves_dict())
        self.app.escrever("SISTEMA", "Testando as IAs configuradas...")
        threading.Thread(target=core.diagnosticar_ia, daemon=True).start()

    def _aba_voz(self, f, rotulos):
        self._titulo(f, "Voz do Delta")
        self._linha(f, "Voz", self._menu(self.v_voz, VOZES, VOZ_ROTULO))
        self._linha(f, "Frases faladas (máx.)", self._spin(self.v_frases, 1, 10))
        self._titulo(f, "Escuta")
        self._linha(f, "Microfone", self._menu(self.v_mic, rotulos))
        if not self.mics:
            _rotulo(f, "Nenhum microfone encontrado: a escuta por voz não vai funcionar. Ligue um fone "
                       "com microfone ou um microfone USB.", fg=WARN, wraplength=600,
                    justify="left", font=("Segoe UI", 8)).pack(fill="x")
        self._linha(f, "Reconhecimento",
                    self._menu(self.v_whisper, ["tiny", "base", "small", "medium"], WHISPER_ROTULO))
        _rotulo(f, "Quanto maior, mais preciso e mais lento. 'small' é o equilíbrio recomendado.",
                font=("Segoe UI", 8)).pack(fill="x")
        fl = tk.Frame(f, bg=PANEL)
        fl.pack(fill="x", pady=3)
        _rotulo(fl, "Sensibilidade", width=20).pack(side="left")
        tk.Scale(fl, from_=0.003, to=0.060, resolution=0.001, orient="horizontal", variable=self.v_limiar,
                 length=220, bg=PANEL, fg=TXT, troughcolor=CARD2, highlightthickness=0, bd=0,
                 activebackground=ACC).pack(side="left")
        _rotulo(f, "← mais sensível    |    menos sensível → (ajuda contra ruído)",
                font=("Segoe UI", 8)).pack(fill="x")
        self._linha(f, "Modo conversa (s)", self._spin(self.v_conversa, 5, 60))
        _check(f, "Exigir a palavra \"Delta\" para dar comandos", self.v_exigir).pack(fill="x", pady=(6, 0))
        _rotulo(f, "Desmarcado: tudo que você falar vira comando e vai para a IA (use com o PC só seu).",
                font=("Segoe UI", 8)).pack(fill="x")

    def _aba_mente(self, f):
        self._titulo(f, "Traços de personalidade (por cima do estilo escolhido)")
        _rotulo(f, "Marque o que combina com você. Eles valem junto com o Estilo da aba 'IA e personalidade'.",
                wraplength=600, justify="left", font=("Segoe UI", 8)).pack(fill="x", pady=(0, 4))
        for chave, texto in core.TRACOS.items():
            _check(f, texto.split(":")[0].capitalize() + " — " + texto.split(":", 1)[1].strip()[:70],
                   self.v_tracos[chave], font=("Segoe UI", 9)).pack(fill="x")
        self._titulo(f, "O que o Delta lembra de você")
        texto_mem = core.memoria_texto().strip()
        self.t_mem = _caixa(f, texto_mem or "Ainda não sei nada de você. Fale com o Delta no dia a dia (\"meu "
                                          "nome é...\", \"gosto de...\") ou ensine aqui na aba Conversa.", altura=7,
                            largura=70, fonte=(MONO, 8))
        self.t_mem.pack(fill="x")
        self._travar(self.t_mem)
        linha = tk.Frame(f, bg=PANEL)
        linha.pack(fill="x", pady=4)
        Botao(linha, "Atualizar", lambda: self._recarregar_memoria(), largura=110, altura=30).pack(side="left")
        Botao(linha, "Apagar a conversa lembrada", self._apagar_conversa, largura=210, altura=30).pack(
            side="left", padx=8)
        _rotulo(f, "Para o Delta esquecer um fato, diga: \"Delta, esqueça que ...\".", font=("Segoe UI", 8)).pack(
            fill="x")
        self._titulo(f, "Avisos e escuta")
        _check(f, "Avisar a agenda do dia (lembretes e rotinas) ao abrir", self.v_agenda).pack(fill="x")
        _check(f, "Avisar quando a bateria estiver baixa", self.v_bateria).pack(fill="x")
        _check(f, "Falar em cima do Delta interrompe a fala dele", self.v_interromper).pack(fill="x")
        _check(f, "Bipes de aviso (começou a ouvir / não entendeu)", self.v_sons).pack(fill="x")
        fl = tk.Frame(f, bg=PANEL)
        fl.pack(fill="x", pady=3)
        _rotulo(fl, "Pausa que encerra a sua fala (s)", width=30).pack(side="left")
        tk.Spinbox(fl, from_=0.4, to=2.0, increment=0.1, textvariable=self.v_silencio, width=6, bg=CARD2,
                   fg=TXT, bd=0, buttonbackground=CARD2, insertbackground=TXT,
                   highlightthickness=0).pack(side="left")

    @staticmethod
    def _travar(caixa, travar=True):
        """Text do Tk: desabilitado continua legível (não existe disabledforeground)."""
        caixa.config(state="disabled" if travar else "normal")

    def _recarregar_memoria(self):
        texto = core.memoria_texto().strip()
        self.t_mem.config(state="normal")
        self.t_mem.delete("1.0", "end")
        self.t_mem.insert("1.0", texto or "Ainda não sei nada de você. Fale com o Delta no dia a dia ou ensine "
                                          "por aqui.")
        self._travar(self.t_mem)

    def _apagar_conversa(self):
        if messagebox.askyesno("Delta", "Apagar a conversa lembrada entre aberturas? A memória de fatos continua.",
                               parent=self):
            core.limpar_historico()
            self.app.escrever("SISTEMA", "Conversa lembrada apagada.")

    def _aba_geral(self, f):
        self._titulo(f, "Atalhos globais")
        self._linha(f, "Falar agora", lambda p: _entrada(p, self.v_hk_falar, 24))
        self._linha(f, "Parar a fala", lambda p: _entrada(p, self.v_hk_parar, 24))
        _rotulo(f, "Ex.: ctrl+alt+d  (mudar exige reabrir o Delta)", font=("Segoe UI", 8)).pack(fill="x")
        self._titulo(f, "Aparência e dia a dia")
        self._linha(f, "Tema (reabrir)", self._menu(self.v_tema, list(THEMES), THEME_ROTULO))
        self._linha(f, "Cidade (clima)", lambda p: _entrada(p, self.v_cidade, 24))
        _check(f, "Falar \"todos os sistemas online\" ao abrir", self.v_saudacao).pack(fill="x", pady=(6, 0))
        self._titulo(f, "Aplicativo")
        linha = tk.Frame(f, bg=PANEL)
        linha.pack(fill="x", pady=4)
        Botao(linha, "Criar atalhos (Área de Trabalho)", self._atalhos, largura=230, altura=34).pack(side="left")
        Botao(linha, "Abrir pasta do Delta", lambda: os.startfile(str(BASE)), largura=170,
              altura=34).pack(side="left", padx=8)

    def _aba_integ(self, f):
        self._titulo(f, "WhatsApp")
        _check(f, "Apertar Enter sozinho para enviar", self.v_enter).pack(fill="x")
        self._linha(f, "Espera ao abrir (s)", self._spin(self.v_espera, 2, 20))
        self._titulo(f, "Discord  -  um por linha, no formato  nome = url")
        hooks = core.CFG.get("discord_webhooks") or {}
        self.t_hooks = _caixa(f, "\n".join(f"{k} = {v}" for k, v in hooks.items()), altura=3, largura=70)
        self.t_hooks.pack(fill="x")
        _rotulo(f, "Exemplo:  meucanal = https://discord.com/api/webhooks/123/abc   "
                   "(Discord → Configurações do canal → Integrações → Webhooks)",
                wraplength=600, justify="left", font=("Segoe UI", 8)).pack(fill="x")
        if not hooks:
            _rotulo(f, "Nenhum webhook cadastrado ainda — é opcional. Sem ele, o Delta não manda mensagem no "
                       "Discord.", font=("Segoe UI", 8), fg=WARN).pack(fill="x")

        self._titulo(f, "Atalhos pessoais  -  um por linha, no formato  nome = destino")
        atalhos = core.CFG.get("atalhos") or {}
        self.t_atalhos = _caixa(f, "\n".join(f"{k} = {v}" for k, v in atalhos.items()), altura=4, largura=70)
        self.t_atalhos.pack(fill="x")
        _rotulo(f, "Exemplos:  trabalho = C:/Users/voce/Desktop/trabalho   |   youtube = youtube.com   |   "
                   "musica = C:/Musicas/playlist.mp3\nDepois é só dizer: \"Delta, abre o trabalho\".",
                wraplength=600, justify="left", font=("Segoe UI", 8)).pack(fill="x")
        if not atalhos:
            _rotulo(f, "Nenhum atalho criado ainda — é opcional. Crie um acima e o Delta passa a abrir por voz.",
                    font=("Segoe UI", 8), fg=WARN).pack(fill="x")

    def _aba_seg(self, f):
        self._titulo(f, "O quanto o Delta pode fazer sozinho")
        self._linha(f, "Modo de permissão", self._menu(self.v_modo, MODOS))
        for m in MODOS:
            _rotulo(f, f"• {m}: {MODO_DESC[m]}", wraplength=600, justify="left").pack(fill="x", pady=1)
        _rotulo(f, "Depois que a IA lê a internet ou a saída de um comando, ela volta a pedir confirmação "
                   "(proteção contra sites que tentam dar ordens escondidas).",
                wraplength=600, justify="left", fg=WARN).pack(fill="x", pady=(10, 0))
        self._titulo(f, "Transparência e recuperação")
        linha = tk.Frame(f, bg=PANEL)
        linha.pack(fill="x", pady=4)

        def abrir(p):
            p.mkdir(exist_ok=True)
            os.startfile(str(p))

        Botao(linha, "Pasta de backups", lambda: abrir(core.BACKUP_DIR), largura=150, altura=34).pack(side="left")
        Botao(linha, "Registro de ações", lambda: os.startfile(str(core.ACOES_LOG)) if core.ACOES_LOG.exists()
              else messagebox.showinfo("Delta", "Ainda não há ações registradas.", parent=self),
              largura=150, altura=34).pack(side="left", padx=8)
        _rotulo(f, "Toda alteração de arquivo guarda uma cópia: peça \"desfaz a última alteração\".",
                font=("Segoe UI", 8)).pack(fill="x", pady=(6, 0))

    # ---- ações
    def _atalhos(self):
        ok = criar_atalhos()
        messagebox.showinfo("Delta", "Atalhos criados na Área de Trabalho e no Menu Iniciar." if ok
                            else "Não consegui criar os atalhos.", parent=self)

    @staticmethod
    def _pares(texto):
        saida = {}
        for linha in texto.splitlines():
            if "=" in linha:
                k, v = linha.split("=", 1)
                if k.strip() and v.strip():
                    saida[k.strip()] = v.strip()
        return saida

    def salvar(self):
        antigo = (core.CFG.get("hotkey_falar"), core.CFG.get("hotkey_parar"),
                  core.CFG.get("modelo_whisper"), core.CFG.get("tema", "Verde Delta"))
        try:
            conversa, espera, frases = int(self.v_conversa.get()), int(self.v_espera.get()), int(self.v_frases.get())
            limiar, temp = float(self.v_limiar.get()), float(self.v_temp.get())
        except (tk.TclError, ValueError):
            messagebox.showwarning("Delta", "Confira os campos numéricos.", parent=self)
            return
        mic_idx = next((i for i, r in self.mics if r == self.v_mic.get()), core.CFG.get("microfone"))
        preset = self.v_preset.get()
        novos = {
            **self._chaves_dict(),
            "provedor": self.v_prov.get(),
            "ollama_model": self.v_omodel.get().strip(),
            "persona_preset": preset,
            "tratamento": self.v_trat.get().strip() or "senhor",
            "temperatura": round(temp, 2),
            "max_tokens": int(self.v_maxtok.get()),
            "lembrar_conversa": bool(self.v_lembrar.get()),
            "voz": self.v_voz.get(),
            "fala_max_frases": frases,
            "microfone": mic_idx,
            "modelo_whisper": self.v_whisper.get(),
            "limiar_silencio": round(limiar, 4),
            "segundos_modo_conversa": conversa,
            "exigir_ativacao": bool(self.v_exigir.get()),
            "cidade_padrao": self.v_cidade.get().strip() or "São Paulo",
            "hotkey_falar": self.v_hk_falar.get().strip(),
            "hotkey_parar": self.v_hk_parar.get().strip(),
            "tema": self.v_tema.get(),
            "saudacao_ao_iniciar": bool(self.v_saudacao.get()),
            "whatsapp_auto_enter": bool(self.v_enter.get()),
            "espera_envio_segundos": espera,
            "modo_permissao": self.v_modo.get(),
            "silencio_para_falar": round(float(self.v_silencio.get()), 2),
            "interromper_falando": bool(self.v_interromper.get()),
            "sons": bool(self.v_sons.get()),
            "modo_resposta": self.v_resposta.get(),
            "confirmacoes": self.v_confirm.get(),
            "aviso_agenda": bool(self.v_agenda.get()),
            "aviso_bateria": bool(self.v_bateria.get()),
            "tracos": [k for k, v in self.v_tracos.items() if v.get()],
            "discord_webhooks": self._pares(self.t_hooks.get("1.0", "end")),
            "atalhos": self._pares(self.t_atalhos.get("1.0", "end")),
        }
        if preset == "Personalizada":
            novos["persona_texto"] = self.t_persona.get("1.0", "end").strip()
        if novos["modo_permissao"] == "total" and core.CFG.get("modo_permissao") != "total":
            if not messagebox.askyesno("Delta", "No modo TOTAL o Delta deixa de pedir confirmação: ele poderá "
                                       "apagar arquivos e executar programas por conta própria.\n\n"
                                       "Ativar mesmo assim?", parent=self, icon="warning", default="no"):
                return
        core.salvar_config(novos)
        self.app.escrever("SISTEMA", "Configurações salvas. Testando a IA...")
        threading.Thread(target=core.diagnosticar_ia, daemon=True).start()
        if antigo != (novos["hotkey_falar"], novos["hotkey_parar"], novos["modelo_whisper"], novos["tema"]):
            self.app.escrever("SISTEMA", "Atalhos, reconhecimento de voz e tema só mudam ao reabrir o Delta.")
        self.app.atualizar_rodape()
        self.destroy()


class Contatos(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.title("Contatos - Delta")
        self.configure(bg=PANEL)
        self.transient(app)
        self.resizable(False, False)
        self.dados = core.carregar_contatos()

        esq = tk.Frame(self, bg=PANEL)
        esq.grid(row=0, column=0, padx=(16, 8), pady=16, sticky="n")
        self.lista = tk.Listbox(esq, width=24, height=14, bg=CARD, fg=TXT, bd=0, highlightthickness=0,
                                selectbackground=ACC, selectforeground=BG, activestyle="none",
                                exportselection=False, font=("Segoe UI", 10))
        self.lista.pack()
        self.lista.bind("<<ListboxSelect>>", self._escolher)

        dir_ = tk.Frame(self, bg=PANEL)
        dir_.grid(row=0, column=1, padx=(8, 16), pady=16, sticky="n")
        self.v_nome, self.v_zap, self.v_mail = tk.StringVar(), tk.StringVar(), tk.StringVar()
        for rot, var in (("Nome", self.v_nome), ("WhatsApp (DDD + número)", self.v_zap), ("E-mail", self.v_mail)):
            _rotulo(dir_, rot).pack(fill="x", pady=(6, 0))
            _entrada(dir_, var, 30).pack(fill="x", ipady=4)
        _rotulo(dir_, "Só números no WhatsApp. Ex.: 11988887777", font=("Segoe UI", 8)).pack(fill="x", pady=(2, 8))
        Botao(dir_, "Salvar contato", self._salvar, cor=PRIMARIO, hover=PRIMARIO_H, largura=200).pack(pady=3)
        Botao(dir_, "Remover", self._remover, largura=200).pack(pady=3)
        Botao(dir_, "Novo", self._novo, largura=200).pack(pady=3)
        self._recarregar()
        self.update_idletasks()
        self.geometry("+%d+%d" % (app.winfo_x() + 80, app.winfo_y() + 60))
        try:
            self.wait_visibility()
            self.grab_set()
        except tk.TclError:
            pass

    def _recarregar(self):
        self.lista.delete(0, "end")
        for nome in sorted(self.dados, key=str.lower):
            self.lista.insert("end", nome)

    def _escolher(self, _e=None):
        sel = self.lista.curselection()
        if not sel:
            return
        nome = self.lista.get(sel[0])
        d = self.dados.get(nome, {})
        self.v_nome.set(nome)
        self.v_zap.set(d.get("whatsapp", ""))
        self.v_mail.set(d.get("email", ""))

    def _novo(self):
        self.lista.selection_clear(0, "end")
        self.v_nome.set("")
        self.v_zap.set("")
        self.v_mail.set("")

    def _salvar(self):
        nome = self.v_nome.get().strip()
        if not nome:
            messagebox.showwarning("Delta", "Digite o nome do contato.", parent=self)
            return
        d = {}
        zap = "".join(c for c in self.v_zap.get() if c.isdigit())
        if zap:
            d["whatsapp"] = zap
        if self.v_mail.get().strip():
            d["email"] = self.v_mail.get().strip()
        self.dados[nome] = d
        core.salvar_contatos(self.dados)
        self._recarregar()

    def _remover(self):
        nome = self.v_nome.get().strip()
        if nome in self.dados and messagebox.askyesno("Delta", f"Remover {nome}?", parent=self):
            del self.dados[nome]
            core.salvar_contatos(self.dados)
            self._recarregar()
            self._novo()


# ------------------------------------------------------------
# Janela principal
# ------------------------------------------------------------

ATALHOS_RAPIDOS = [("☀ Resumo do dia", "resumo do dia"), ("🎯 Missões", "missões de hoje"),
                   ("🧠 Memória", "o que você lembra sobre mim"), ("👁 Ver tela", "o que tem na minha tela"),
                   ("⛅ Clima", "previsão do tempo"), ("⏯ Pausar", "pausar música")]


class BoasVindas(tk.Toplevel):
    """Primeira execução: explica o que é o Delta e pede a chave gratuita da IA."""

    PASSOS = [
        ("1. O que é o Delta",
         "O Delta é seu assistente pessoal no computador: você fala \"Delta\" (ou aperta Ctrl+Alt+D) e ele "
         "conversa, abre programas, organiza arquivos, cria lembretes, faz contratos e muito mais.\n\n"
         "Para pensar e conversar, ele usa uma inteligência artificial gratuita da Groq. Falta só a sua chave, "
         "e ela é grátis."),
        ("2. Pegue sua chave grátis",
         "1) Clique no botão abaixo para abrir o site da Groq.\n"
         "2) Crie uma conta (pode entrar com o Google).\n"
         "3) Clique em \"Create API Key\", dê um nome qualquer e copie a chave.\n\n"
         "A chave começa com gsk_. Guarde ela: é sua e não custa nada."),
        ("3. Cole a chave aqui",
         "Cole a chave no campo abaixo e clique em Testar. Se estiver certa, o Delta fica pronto na hora."),
    ]

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Bem-vindo ao Delta")
        self.configure(bg=PANEL)
        self.transient(app)
        self.resizable(False, False)
        self.passo = 0
        self.v_chave = tk.StringVar()
        self.protocol("WM_DELETE_WINDOW", self._mais_tarde)

        tk.Label(self, text="▲ DELTA", bg=PANEL, fg=ACC, font=(MONO, 24, "bold")).pack(pady=(18, 0))
        tk.Label(self, text="CONFIGURAÇÃO INICIAL", bg=PANEL, fg=MUTED, font=(MONO, 9)).pack(pady=(0, 12))

        self.corpo = tk.Frame(self, bg=PANEL, width=560, height=230)
        self.corpo.pack(padx=26)
        self.corpo.pack_propagate(False)
        self.titulo = tk.Label(self.corpo, text="", bg=PANEL, fg=ACC, font=("Segoe UI", 13, "bold"),
                               anchor="w", justify="left")
        self.titulo.pack(fill="x", pady=(0, 8))
        self.texto = tk.Label(self.corpo, text="", bg=PANEL, fg=TXT, font=("Segoe UI", 10),
                              wraplength=540, justify="left", anchor="nw")
        self.texto.pack(fill="both", expand=True)

        self.area_chave = tk.Frame(self, bg=PANEL)
        _entrada(self.area_chave, self.v_chave, 52, show="•").pack(fill="x", ipady=6)
        self.lbl_status = tk.Label(self.area_chave, text="", bg=PANEL, fg=MUTED, font=("Segoe UI", 9),
                                   wraplength=540, justify="left")
        self.lbl_status.pack(fill="x", pady=(6, 0))

        rodape = tk.Frame(self, bg=PANEL)
        rodape.pack(fill="x", padx=26, pady=16)
        Botao(rodape, "Depois", self._mais_tarde, largura=110, altura=36).pack(side="left")
        self.btn_voltar = Botao(rodape, "◀ Voltar", self._voltar, largura=110, altura=36)
        self.btn_voltar.pack(side="left", padx=8)
        self.btn_principal = Botao(rodape, "Continuar ▶", self._avancar, cor=PRIMARIO, hover=PRIMARIO_H,
                                   largura=200, altura=36)
        self.btn_principal.pack(side="right")

        self._mostrar()
        self.update_idletasks()
        self.geometry("+%d+%d" % (app.winfo_x() + 130, app.winfo_y() + 90))
        try:
            self.wait_visibility()
            self.grab_set()
        except tk.TclError:
            pass

    def _mostrar(self):
        titulo, texto = self.PASSOS[self.passo]
        self.titulo.configure(text=titulo)
        self.texto.configure(text=texto)
        if self.passo == 2:
            self.area_chave.pack(fill="x", padx=26, pady=(4, 0))
            self.btn_principal.definir(texto="Testar e começar")
        else:
            self.area_chave.pack_forget()
            self.btn_principal.definir(texto="Continuar ▶")
        self.btn_voltar.pack_forget()
        if self.passo > 0:
            self.btn_voltar.pack(side="left", padx=8)

    def _abrir_groq(self):
        try:
            webbrowser.open("https://console.groq.com/keys")
        except Exception:
            pass

    def _voltar(self):
        if self.passo > 0:
            self.passo -= 1
            self._mostrar()

    def _avancar(self):
        if self.passo < 2:
            self.passo += 1
            self._mostrar()
            if self.passo == 1:
                self._abrir_groq()
            return
        chave = self.v_chave.get().strip()
        self.lbl_status.configure(text="Testando a chave...", fg=WARN)
        self.update_idletasks()

        def testar():
            ok, msg = core.testar_chave_groq(chave)
            self.after(0, lambda: self._resultado(ok, msg, chave))

        threading.Thread(target=testar, daemon=True).start()

    def _resultado(self, ok, msg, chave):
        if ok:
            core.salvar_chave_groq(chave)
            self.lbl_status.configure(text=msg, fg=OK)
            self.app.escrever("SISTEMA", "Chave da IA salva. O Delta está pronto.")
            self.app.after(600, self.destroy)
        else:
            self.lbl_status.configure(text=msg, fg=BAD)

    def _mais_tarde(self):
        self.app.escrever("SISTEMA", "Sem chave de IA por enquanto. Para configurar depois: Configurações > "
                                     "Provedores (ou diga \"Delta, configurar a chave\").")
        self.destroy()


class Dicas(tk.Toplevel):
    """Cartão de primeiros passos: o que falar, o que configurar, atalhos."""

    def __init__(self, app, sempre=False):
        super().__init__(app)
        self.app = app
        self.sempre = sempre
        self.title("Ajuda e primeiros passos do Delta" if sempre else "Primeiros passos no Delta")
        self.configure(bg=PANEL)
        self.resizable(False, False)
        self.transient(app)
        self.protocol("WM_DELETE_WINDOW", self.destroy)

        tk.Label(self, text="PRIMEIROS PASSOS", bg=PANEL, fg=ACC, font=(MONO, 13, "bold")).pack(
            pady=(16, 2))
        tk.Label(self, text="Tudo começa dizendo \"Delta\" e o que você quer.",
                 bg=PANEL, fg=MUTED, font=("Segoe UI", 10)).pack(pady=(0, 12))

        corpo = tk.Frame(self, bg=PANEL)
        corpo.pack(padx=22, fill="x")

        self._secao(corpo, "Fale assim",
                    "\u2022 \"Delta, abre o Chrome\"\n"
                    "\u2022 \"Delta, me lembra de pagar a conta amanhã às 9\"\n"
                    "\u2022 \"Delta, o que tem na minha tela?\"\n"
                    "\u2022 \"Delta, organiza minha pasta de Downloads\"\n"
                    "\u2022 \"Delta, resumo do dia\"")

        self._secao(corpo, "Sem falar (digite ou use os atalhos)",
                    "Ctrl+Alt+D fala um comando sem dizer \"Delta\"   \u2022   Ctrl+Alt+S cala a voz\n"
                    "A caixa de texto no rodapé da janela também funciona.\n"
                    "Um bipe curto avisa quando ele começa a ouvir; dois bipes graves, quando não entendeu.")

        self._secao(corpo, "Deixe do seu jeito",
                    "Configurações: seu nome, como quer ser chamado, a personalidade e a voz.\n"
                    "Botão Mente: o que o Delta lembra e as rotinas que ele faz sozinho.")

        # conferência rápida do computador (roda em segundo plano)
        self.lbl_diag = tk.Frame(corpo, bg=PANEL)
        self.lbl_diag.pack(fill="x", pady=(0, 10))
        tk.Label(self.lbl_diag, text="Conferindo o seu computador...", bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 10), anchor="w").pack(fill="x")
        threading.Thread(target=self._diagnostico, daemon=True).start()

        rodape = tk.Frame(self, bg=PANEL)
        rodape.pack(fill="x", padx=22, pady=(6, 16))
        if sempre:
            Botao(rodape, "Fechar", self.destroy, largura=140, altura=34).pack(side="left")
        else:
            Botao(rodape, "Não mostrar de novo", self._nao_mostrar, largura=180,
                  altura=34).pack(side="left")
        Botao(rodape, "Começar", self.destroy, cor=PRIMARIO, hover=PRIMARIO_H, largura=140,
              altura=34).pack(side="right")

        self.update_idletasks()
        self.geometry("+%d+%d" % (app.winfo_x() + 150, app.winfo_y() + 120))
        try:
            self.wait_visibility()
            self.grab_set()
        except tk.TclError:
            pass

    def _secao(self, pai, titulo, texto):
        bloco = tk.Frame(pai, bg=PANEL)
        bloco.pack(fill="x", pady=(0, 14))
        tk.Label(bloco, text=titulo, bg=PANEL, fg=ACC, font=("Segoe UI", 10, "bold"),
                 anchor="w").pack(fill="x")
        tk.Label(bloco, text=texto, bg=PANEL, fg=TXT, font=("Segoe UI", 10), justify="left",
                 anchor="w", wraplength=520).pack(fill="x", pady=(4, 0))

    def _diagnostico(self):
        try:
            achados = core.diagnostico_inicial()
        except Exception as e:
            achados = [("aviso", f"Não consegui conferir o computador ({e}).")]
        self.after(0, lambda: self._mostrar_diagnostico(achados))

    def _mostrar_diagnostico(self, achados):
        try:
            for w in self.lbl_diag.winfo_children():
                w.destroy()
        except tk.TclError:
            return
        icone = {"ok": "✔", "aviso": "•", "erro": "✖"}
        cor = {"ok": OK, "aviso": WARN, "erro": BAD}
        for nivel, texto in achados:
            tk.Label(self.lbl_diag, text=f"{icone.get(nivel, '•')}  {texto}", bg=PANEL,
                     fg=cor.get(nivel, MUTED), font=("Segoe UI", 10), justify="left", anchor="w",
                     wraplength=520).pack(fill="x")
        if any(n == "erro" for n, _ in achados):
            Botao(self.lbl_diag, "Configurar a IA agora", lambda: (self.destroy(), BoasVindas(self.app)),
                  cor=PRIMARIO, hover=PRIMARIO_H, largura=190, altura=32).pack(anchor="w", pady=(8, 0))
        self.update_idletasks()

    def _nao_mostrar(self):
        core.salvar_config({"mostrar_dicas": False})
        self.destroy()


class Mente(tk.Toplevel):
    """Painel da mente do Delta: memória, agendamentos de rotinas e a lista de rotinas."""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Mente do Delta - memória, rotinas e agenda")
        self.configure(bg=PANEL)
        self.transient(app)
        self.resizable(False, False)

        tk.Label(self, text="▲ MENTE", bg=PANEL, fg=ACC, font=(MONO, 18, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=16, pady=(14, 0))
        tk.Label(self, text="O que o Delta lembra, o que ele faz sozinho e em que horário.",
                 bg=PANEL, fg=MUTED, font=("Segoe UI", 9)).grid(row=1, column=0, columnspan=2,
                                                                sticky="w", padx=16, pady=(0, 8))

        # ----- memória
        esq = tk.Frame(self, bg=PANEL)
        esq.grid(row=2, column=0, sticky="n", padx=(16, 8), pady=6)
        tk.Label(esq, text="MEMÓRIA", bg=PANEL, fg=ACC, font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.mem = _caixa(esq, "", altura=16, largura=46, fonte=(MONO, 9))
        self.mem.pack()
        linha = tk.Frame(esq, bg=PANEL)
        linha.pack(fill="x", pady=4)
        Botao(linha, "Atualizar", self._carregar, largura=110, altura=30).pack(side="left")
        Botao(linha, "Apagar a conversa lembrada", self._apagar_conversa, largura=200,
              altura=30).pack(side="left", padx=8)
        novo = tk.Frame(esq, bg=PANEL)
        novo.pack(fill="x", pady=(6, 0))
        self.v_fato = tk.StringVar()
        _entrada(novo, self.v_fato, 34).pack(side="left", fill="x", expand=True, ipady=4)
        Botao(novo, "Ensinar", self._ensinar, cor=PRIMARIO, hover=PRIMARIO_H, largura=90,
              altura=32).pack(side="left", padx=(6, 0))
        tk.Label(esq, text="Ex.: \"prefiro respostas curtas\" ou \"trabalho com vendas\".",
                 bg=PANEL, fg=MUTED, font=("Segoe UI", 8)).pack(anchor="w")

        # ----- rotinas e agenda
        dir_ = tk.Frame(self, bg=PANEL)
        dir_.grid(row=2, column=1, sticky="n", padx=(8, 16), pady=6)
        tk.Label(dir_, text="ROTINAS SALVAS", bg=PANEL, fg=ACC, font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.lista_rot = tk.Listbox(dir_, width=40, height=6, bg=CARD, fg=TXT, bd=0, highlightthickness=0,
                                    selectbackground=ACC, selectforeground=BG, activestyle="none",
                                    exportselection=False, font=("Segoe UI", 10))
        self.lista_rot.pack(fill="x")
        par = tk.Frame(dir_, bg=PANEL)
        par.pack(fill="x", pady=4)
        Botao(par, "▶ Executar agora", self._executar, cor=PRIMARIO, hover=PRIMARIO_H, largura=140,
              altura=30).pack(side="left")
        Botao(par, "Apagar", self._apagar_rotina, largura=90, altura=30).pack(side="left", padx=8)
        tk.Label(dir_, text="Crie rotinas falando com o Delta: \"Delta, crie a rotina modo trabalho que abre o "
                            "VS Code, o Chrome e o Spotify\".", bg=PANEL, fg=MUTED, wraplength=330,
                 justify="left", font=("Segoe UI", 8)).pack(anchor="w", pady=(2, 8))

        tk.Label(dir_, text="AGENDAMENTOS (rodam sozinhos)", bg=PANEL, fg=ACC,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.lista_ag = tk.Listbox(dir_, width=40, height=5, bg=CARD, fg=TXT, bd=0, highlightthickness=0,
                                   selectbackground=ACC, selectforeground=BG, activestyle="none",
                                   exportselection=False, font=("Segoe UI", 10))
        self.lista_ag.pack(fill="x")
        form = tk.Frame(dir_, bg=PANEL)
        form.pack(fill="x", pady=4)
        self.v_hora = tk.StringVar(value="08:00")
        self.v_dias = tk.StringVar()
        _entrada(form, self.v_hora, 6).pack(side="left", ipady=3)
        tk.Label(form, text="  dias (seg,ter,... vazio = todos)", bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 8)).pack(side="left")
        _entrada(form, self.v_dias, 14).pack(side="left", ipady=3, padx=(4, 0))
        par2 = tk.Frame(dir_, bg=PANEL)
        par2.pack(fill="x")
        Botao(par2, "Agendar a rotina selecionada", self._agendar, largura=200, altura=30).pack(side="left")
        Botao(par2, "Cancelar agendamento", self._cancelar_ag, largura=170, altura=30).pack(side="left", padx=8)

        rodape = tk.Frame(self, bg=PANEL)
        rodape.grid(row=3, column=0, columnspan=2, sticky="e", padx=16, pady=(8, 14))
        Botao(rodape, "Fechar", self.destroy, largura=100).pack(side="right")

        self._carregar()
        self.update_idletasks()
        self.geometry("+%d+%d" % (app.winfo_x() + 70, app.winfo_y() + 50))
        try:
            self.wait_visibility()
            self.grab_set()
        except tk.TclError:
            pass

    def _carregar(self):
        self.mem.config(state="normal")
        self.mem.delete("1.0", "end")
        self.mem.insert("1.0", core.memoria_texto())
        self.mem.config(state="disabled")
        self.lista_rot.delete(0, "end")
        for nome in core._ler_rotinas():
            self.lista_rot.insert("end", nome)
        self.lista_ag.delete(0, "end")
        for a in core._ler_agenda():
            dias = ",".join(a.get("dias") or []) or "todos"
            self.lista_ag.insert("end", f"{a['hora']}  {a['rotina']}  ({dias})"
                                        + ("" if a.get("ativa", True) else "  [pausado]"))

    def _apagar_conversa(self):
        if messagebox.askyesno("Delta", "Apagar a conversa lembrada entre aberturas? A memória de fatos continua.",
                               parent=self):
            core.limpar_historico()
            self._carregar()

    def _ensinar(self):
        fato = self.v_fato.get().strip()
        if not fato:
            return
        core.lembrar_fato(fato)
        self.v_fato.set("")
        self._carregar()

    def _selecionada(self, lista):
        sel = lista.curselection()
        return lista.get(sel[0]) if sel else ""

    def _executar(self):
        nome = self._selecionada(self.lista_rot)
        if nome:
            threading.Thread(target=core.t_executar_rotina, args=(nome,), daemon=True).start()
            self.app.escrever("SISTEMA", f"Executando a rotina {nome}...")

    def _apagar_rotina(self):
        nome = self._selecionada(self.lista_rot)
        if nome and messagebox.askyesno("Delta", f"Apagar a rotina '{nome}'?", parent=self):
            core.t_apagar_rotina(nome)
            self._carregar()

    def _agendar(self):
        nome = self._selecionada(self.lista_rot)
        if not nome:
            messagebox.showinfo("Delta", "Escolha uma rotina na lista de cima.", parent=self)
            return
        dias = [d.strip() for d in self.v_dias.get().split(",") if d.strip()]
        msg = core.t_agendar_rotina(nome, self.v_hora.get(), dias)
        self.app.escrever("SISTEMA", msg)
        self._carregar()

    def _cancelar_ag(self):
        sel = self._selecionada(self.lista_ag)
        if not sel:
            return
        nome = sel.split()[1] if len(sel.split()) > 1 else sel
        self.app.escrever("SISTEMA", core.t_cancelar_agendamento(nome))
        self._carregar()


class Contratos(tk.Toplevel):
    """Faz um contrato: tipo, arquivo de base, campos e o estilo do documento."""

    TIPOS = [("Compra e venda", "compra_venda"), ("Locação (aluguel)", "locacao"),
             ("Prestação de serviços", "prestacao_servicos"), ("Comodato", "comodato"),
             ("Doação", "doacao"), ("Permuta", "permuta"), ("Trabalho", "trabalho"),
             ("Confissão de dívida", "confissao_divida"), ("Confidencialidade (NDA)", "nda"),
             ("Contrato social", "contrato_social"), ("Cessão de direitos", "cessao_direitos"),
             ("Parceria", "parceria")]

    FONTES = ["Times New Roman", "Arial", "Calibri", "Georgia", "Verdana"]

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Contratos - Delta")
        self.configure(bg=PANEL)
        self.transient(app)
        self.base = ""
        self.gerado = ""
        self.campos = []          # [(campo, entrada)] para ler depois
        self._fila = queue.Queue()

        tk.Label(self, text="CONTRATOS", bg=PANEL, fg=ACC, font=(MONO, 15, "bold")).pack(
            anchor="w", padx=18, pady=(12, 0))
        tk.Label(self, text="Escolha o tipo, mande um contrato seu (opcional) e preencha os campos.",
                 bg=PANEL, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w", padx=18, pady=(0, 6))

        corpo = tk.Frame(self, bg=PANEL)
        corpo.pack(fill="both", expand=True, padx=18)

        # ---- tipo + base
        linha = tk.Frame(corpo, bg=PANEL)
        linha.pack(fill="x", pady=3)
        tk.Label(linha, text="Tipo", width=12, anchor="w", bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 9)).pack(side="left")
        self.v_tipo = tk.StringVar(value=self.TIPOS[0][0])
        om = tk.OptionMenu(linha, self.v_tipo, *[t for t, _ in self.TIPOS], command=lambda *_: self._carregar_campos())
        _estilizar_menu(om)
        om.pack(side="left", fill="x", expand=True)

        linha2 = tk.Frame(corpo, bg=PANEL)
        linha2.pack(fill="x", pady=3)
        tk.Label(linha2, text="Contrato base", width=12, anchor="w", bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 9)).pack(side="left")
        self.lbl_base = tk.Label(linha2, text="nenhum (uso o modelo do Delta)", bg=CARD, fg=MUTED,
                                 font=(MONO, 9), anchor="w", padx=8)
        self.lbl_base.pack(side="left", fill="x", expand=True, ipady=4)
        Botao(linha2, "Escolher", self._escolher, altura=28, largura=86).pack(side="left", padx=(6, 0))

        # ---- campos
        tk.Label(corpo, text="CAMPOS DO CONTRATO", bg=PANEL, fg=ACC,
                 font=(MONO, 9, "bold")).pack(anchor="w", pady=(8, 2))
        moldura = tk.Frame(corpo, bg=CARD)
        moldura.pack(fill="both", expand=True)
        self.canvas_campos = tk.Canvas(moldura, bg=CARD, highlightthickness=0, height=230)
        barra = tk.Scrollbar(moldura, orient="vertical", command=self.canvas_campos.yview)
        self.canvas_campos.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.canvas_campos.pack(side="left", fill="both", expand=True)
        self.area_campos = tk.Frame(self.canvas_campos, bg=CARD)
        self.canvas_campos.create_window((0, 0), window=self.area_campos, anchor="nw")
        self.area_campos.bind("<Configure>", lambda e: self.canvas_campos.configure(
            scrollregion=self.canvas_campos.bbox("all")))
        self.canvas_campos.bind_all("<MouseWheel>", self._rolar)

        # ---- estilo do documento
        estilo = tk.LabelFrame(corpo, text=" ESTILO DO DOCUMENTO ", bg=PANEL, fg=ACC, bd=0,
                               font=(MONO, 9, "bold"), labelanchor="nw")
        estilo.pack(fill="x", pady=(8, 2))
        self.v_fonte = tk.StringVar(value="Times New Roman")
        self.v_tam = tk.IntVar(value=12)
        self.v_ent = tk.DoubleVar(value=1.5)
        self.v_marg = tk.DoubleVar(value=2.5)
        self.v_just = tk.BooleanVar(value=True)
        self.v_neg = tk.BooleanVar(value=True)

        l1 = tk.Frame(estilo, bg=PANEL)
        l1.pack(fill="x", pady=2)
        tk.Label(l1, text="Fonte", bg=PANEL, fg=MUTED, font=("Segoe UI", 9)).pack(side="left")
        om2 = tk.OptionMenu(l1, self.v_fonte, *self.FONTES)
        _estilizar_menu(om2)
        om2.pack(side="left", padx=(4, 12))
        tk.Label(l1, text="Tamanho", bg=PANEL, fg=MUTED, font=("Segoe UI", 9)).pack(side="left")
        tk.Spinbox(l1, from_=8, to=20, width=4, textvariable=self.v_tam, bg=CARD2, fg=TXT, bd=0,
                   buttonbackground=CARD2, font=(MONO, 9)).pack(side="left", padx=(4, 12))
        tk.Label(l1, text="Entrelinha", bg=PANEL, fg=MUTED, font=("Segoe UI", 9)).pack(side="left")
        tk.Spinbox(l1, from_=1.0, to=2.5, increment=0.15, width=4, textvariable=self.v_ent, bg=CARD2,
                   fg=TXT, bd=0, buttonbackground=CARD2, font=(MONO, 9)).pack(side="left", padx=(4, 12))
        tk.Label(l1, text="Margem (cm)", bg=PANEL, fg=MUTED, font=("Segoe UI", 9)).pack(side="left")
        tk.Spinbox(l1, from_=0.5, to=5.0, increment=0.5, width=4, textvariable=self.v_marg, bg=CARD2,
                   fg=TXT, bd=0, buttonbackground=CARD2, font=(MONO, 9)).pack(side="left", padx=(4, 0))

        l2 = tk.Frame(estilo, bg=PANEL)
        l2.pack(fill="x", pady=(2, 4))
        tk.Checkbutton(l2, text="Justificado", variable=self.v_just, bg=PANEL, fg=TXT,
                       selectcolor=CARD2, activebackground=PANEL, activeforeground=ACC,
                       font=("Segoe UI", 9), bd=0).pack(side="left")
        tk.Checkbutton(l2, text="Cláusulas em negrito", variable=self.v_neg, bg=PANEL, fg=TXT,
                       selectcolor=CARD2, activebackground=PANEL, activeforeground=ACC,
                       font=("Segoe UI", 9), bd=0).pack(side="left", padx=10)

        self.lbl_msg = tk.Label(corpo, text="", bg=PANEL, fg=MUTED, font=(MONO, 9), anchor="w",
                                wraplength=600, justify="left")
        self.lbl_msg.pack(fill="x", pady=(6, 0))

        rodape = tk.Frame(self, bg=PANEL)
        rodape.pack(fill="x", padx=18, pady=(6, 12))
        Botao(rodape, "Gerar contrato", self._gerar, cor=PRIMARIO, hover=PRIMARIO_H, largura=140).pack(side="right")
        Botao(rodape, "Abrir último", self._abrir, largura=110).pack(side="right", padx=8)
        Botao(rodape, "Abrir pasta", self._abrir_pasta, largura=110).pack(side="right")
        Botao(rodape, "Fechar", self.destroy, largura=90).pack(side="right", padx=8)

        self._carregar_campos()
        self.update_idletasks()
        self.geometry("+%d+%d" % (app.winfo_x() + 60, app.winfo_y() + 30))
        try:
            self.wait_visibility()
            self.grab_set()
        except tk.TclError:
            pass

    # ---------- campos
    def _rolar(self, e):
        try:
            if self.focus_get() and str(self.focus_get()).startswith(str(self.canvas_campos)):
                self.canvas_campos.yview_scroll(int(-e.delta / 120), "units")
        except Exception:
            pass

    def _lista_campos(self):
        if not core.contratos:
            return ["nome_1", "nome_2", "valor_total", "data_assinatura"]
        chave = dict(self.TIPOS).get(self.v_tipo.get(), "compra_venda")
        if self.base:
            texto, _ = core.contratos.ler_contrato(self.base)
            if texto:
                modelo = core.contratos.marcar_automaticamente(texto, chave)
                campos = core.contratos.campos_do_modelo(modelo)
                if campos:
                    return campos
        return list(core.contratos.TIPOS.get(chave, {}).get("campos", [])) or ["nome_1", "nome_2"]

    def _carregar_campos(self):
        valores = {c: (e.get() if hasattr(e, "get") else "") for c, e in getattr(self, "campos", [])}
        for w in self.area_campos.winfo_children():
            w.destroy()
        self.campos = []
        for campo in self._lista_campos()[:40]:
            linha = tk.Frame(self.area_campos, bg=CARD)
            linha.pack(fill="x", padx=8, pady=2)
            nome = core.contratos.rotulo(campo) if core.contratos else campo
            tk.Label(linha, text=nome, width=30, anchor="w", bg=CARD, fg=MUTED,
                     font=("Segoe UI", 9)).pack(side="left")
            ent = tk.Entry(linha, bg=CARD2, fg=TXT, insertbackground=TXT, bd=0, font=(MONO, 10))
            ent.insert(0, valores.get(campo, ""))
            ent.pack(side="left", fill="x", expand=True, ipady=4, padx=(6, 0))
            self.campos.append((campo, ent))

    def _escolher(self):
        f = filedialog.askopenfilename(title="Contrato base",
                                       filetypes=[("Contratos", "*.docx *.pdf *.txt *.md *.rtf"),
                                                  ("Todos", "*.*")])
        if not f:
            return
        self.base = f
        self.lbl_base.config(text=Path(f).name, fg=TXT)
        if core.contratos:
            texto, _erro = core.contratos.ler_contrato(f)
            tipo, _conf = core.contratos.detectar_tipo(texto, f)
            for nome, chave in self.TIPOS:
                if chave == tipo:
                    self.v_tipo.set(nome)
                    break
        self._carregar_campos()

    # ---------- gerar
    def _dados(self):
        return {c: e.get().strip() for c, e in self.campos if e.get().strip()}

    def _estilo(self):
        return {"fonte": self.v_fonte.get(), "tamanho": self.v_tam.get(),
                "entrelinha": self.v_ent.get(), "margem_cm": self.v_marg.get(),
                "justificado": bool(self.v_just.get()), "clausula_negrito": bool(self.v_neg.get()),
                "titulo_negrito": True}

    def _gerar(self):
        if not core.contratos:
            self.lbl_msg.config(text="Módulo de contratos não carregou (delta_contratos.py).", fg=BAD)
            return
        chave = dict(self.TIPOS).get(self.v_tipo.get(), "compra_venda")
        dados, estilo = self._dados(), self._estilo()
        self.lbl_msg.config(text="Gerando o documento...", fg=WARN)
        self.update_idletasks()

        def tarefa():
            try:
                r = core.t_criar_contrato(tipo=chave, arquivo=self.base, dados=dados, estilo=estilo)
            except Exception as e:                     # noqa: BLE001
                r = f"Falhou: {e}"
            self._fila.put(r)                          # a thread só entrega; quem desenha é a janela

        threading.Thread(target=tarefa, daemon=True).start()
        self._consumir()

    def _consumir(self):
        try:
            while True:
                self._fim(self._fila.get_nowait())
        except queue.Empty:
            pass
        if threading.active_count() > 1:
            self.after(120, self._consumir)

    def _fim(self, texto):
        m = re.search(r"([A-Za-z]:\\[^\n]+?\.(docx|txt|md|rtf))", texto)
        self.gerado = m.group(1) if m else ""
        faltando = ""
        for linha in texto.splitlines():
            if linha.lower().startswith("ficaram em branco"):
                faltando = linha.split(":", 1)[-1].strip()
        if self.gerado:
            msg = f"Arquivo gerado: {Path(self.gerado).name}\nEstá bom assim?"
            if faltando:
                msg += f"\n(Ainda em branco: {faltando[:180]})"
            self.lbl_msg.config(text=msg, fg=TXT)
        else:
            self.lbl_msg.config(text=texto[:400], fg=BAD)
        self.app.escrever("SISTEMA", texto)

    def _abrir(self):
        if self.gerado and Path(self.gerado).exists():
            os.startfile(self.gerado)
        else:
            self.lbl_msg.config(text="Gere um contrato primeiro.", fg=WARN)

    def _abrir_pasta(self):
        pasta = Path(self.gerado).parent if self.gerado else (
            core.contratos.pasta_documentos() if core.contratos else Path.home() / "Documents")
        os.startfile(str(pasta))


class Treino(tk.Toplevel):
    """Painel de treino: missões do dia, XP, nível e sequência - com glitch.""" 

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Treino - Delta")
        self.configure(bg=PANEL)
        self.transient(app)

        tk.Label(self, text="S I S T E M A   D E   T R E I N O", bg=PANEL, fg=ACC,
                 font=(MONO, 14, "bold")).pack(anchor="w", padx=18, pady=(12, 0))
        self.lbl_nivel = tk.Label(self, text="", bg=PANEL, fg=TXT, font=(MONO, 10), anchor="w",
                                  wraplength=620, justify="left")
        self.lbl_nivel.pack(anchor="w", padx=18, pady=(2, 6))

        # painel de tarefas com glitch
        self.painel = PainelGlitch(self, altura=300, largura=620)
        self.painel.pack(fill="both", expand=True, padx=18)
        self.lista = tk.Frame(self.painel, bg=CARD)
        self._janela_lista = self.painel.create_window((6, 6), window=self.lista, anchor="nw", tags="conteudo")
        self.painel.bind("<Configure>", lambda e: self.painel.itemconfigure(
            self._janela_lista, width=max(200, e.width - 16)))

        tk.Label(self, text="Áreas (estudo, corpo, mente, trabalho, leitura, habilidade, disciplina):",
                 bg=PANEL, fg=MUTED, font=("Segoe UI", 9), anchor="w").pack(anchor="w", padx=18, pady=(8, 2))
        self.ent_area = tk.Entry(self, bg=CARD2, fg=TXT, insertbackground=TXT, bd=0, font=(MONO, 10))
        self.ent_area.pack(fill="x", padx=18, ipady=5)

        self.lbl_msg = tk.Label(self, text="", bg=PANEL, fg=MUTED, font=(MONO, 9), anchor="w",
                                wraplength=620, justify="left")
        self.lbl_msg.pack(fill="x", padx=18, pady=(6, 0))

        rodape = tk.Frame(self, bg=PANEL)
        rodape.pack(fill="x", padx=18, pady=(6, 12))
        Botao(rodape, "Novas missões", self._novas, cor=PRIMARIO, hover=PRIMARIO_H, largura=140).pack(side="right")
        Botao(rodape, "Salvar áreas", self._salvar_areas, largura=120).pack(side="right", padx=8)
        Botao(rodape, "Histórico", self._historico, largura=110).pack(side="right")
        Botao(rodape, "Fechar", self.destroy, largura=90).pack(side="right", padx=8)

        self.update_idletasks()
        self.geometry("+%d+%d" % (app.winfo_x() + 70, app.winfo_y() + 40))
        self._atualizar()
        try:
            self.wait_visibility()
            self.grab_set()
        except tk.TclError:
            pass

    def _atualizar(self):
        for w in self.lista.winfo_children():
            w.destroy()
        if not core.treino:
            self.lbl_nivel.config(text="Módulo de treino não carregou (delta_treino.py).")
            return
        self.lbl_nivel.config(text=core.treino.progresso_texto())
        pend = [m for m in core.treino.carregar()["missoes"] if not m.get("feita")]
        if not pend:
            tk.Label(self.lista, text=">> SEM MISSÕES PENDENTES <<\nclique em 'Novas missões'", bg=CARD,
                     fg=MUTED, font=(MONO, 10), justify="left").pack(anchor="w", pady=10)
            return
        for m in pend:
            linha = tk.Frame(self.lista, bg=CARD)
            linha.pack(fill="x", pady=4)
            tk.Label(linha, text=" " * 0 + "★" * m["dificuldade"], bg=CARD, fg=ACC,
                     font=(MONO, 10)).pack(side="left")
            caixa = tk.Frame(linha, bg=CARD)
            caixa.pack(side="left", fill="x", expand=True, padx=6)
            tk.Label(caixa, text=f"[{m['id']}] {m['titulo']}  +{m['xp']} XP", bg=CARD, fg=TXT,
                     font=(MONO, 10, "bold"), anchor="w").pack(anchor="w")
            if m.get("descricao"):
                tk.Label(caixa, text=m["descricao"], bg=CARD, fg=MUTED, font=("Segoe UI", 9),
                         anchor="w", wraplength=380, justify="left").pack(anchor="w")
            BotaoGlitch(linha, "CONCLUIR", lambda mid=m["id"], t=m["titulo"]: self._cumprir(mid, t),
                        altura=30, largura=104).pack(side="right")
        self.painel._ruido()

    def _cumprir(self, mid, titulo):
        texto = core.t_concluir_missao(str(mid))
        self.lbl_msg.config(text=texto[:400], fg=TXT)
        self.app.escrever("SISTEMA", texto)
        self.after(520, self._atualizar)      # deixa o glitch terminar antes de redesenhar

    def _novas(self):
        texto = core.t_gerar_missoes()
        self.lbl_msg.config(text="Missões do dia geradas.", fg=TXT)
        self.app.escrever("SISTEMA", texto)
        self._atualizar()

    def _historico(self):
        texto = core.t_historico_treino(7)
        self.lbl_msg.config(text=texto.replace("\n", " | ")[:400], fg=TXT)
        self.app.escrever("SISTEMA", texto)

    def _salvar_areas(self):
        areas = [a.strip() for a in re.split(r"[,/]| e ", self.ent_area.get()) if a.strip()]
        if not areas:
            self.lbl_msg.config(text="Escreva ao menos uma área.", fg=WARN)
            return
        texto = core.t_configurar_treino(areas)
        self.lbl_msg.config(text=texto, fg=TXT)
        self._atualizar()


class App(tk.Tk):
    def __init__(self, minimizado, trava):
        super().__init__()
        self.trava = trava
        self.minimizado = minimizado
        self.q = queue.Queue()
        self.estado = "carregando"
        self.nivel = 0.0
        self.nivel_suave = 0.0
        self.fase = 0.0
        self._ciclo = 0
        self.tray = None
        self.linhas = []              # (frame|None) por linha do chat, para limitar o histórico
        self.anim = []                # balões em animação de digitação: [label, texto, posição]
        self._ia_txt = None
        self._mudo_vis = None
        self._modo_vis = None
        self._avisou_bandeja = False

        self.title("Delta")
        self.configure(bg=BG)
        w = 1060
        h = max(680, min(760, self.winfo_screenheight() - 90))
        self.minsize(920, 660)
        x = max(0, (self.winfo_screenwidth() - w) // 2)
        y = max(0, (self.winfo_screenheight() - h) // 2 - 20)
        self.geometry(f"{w}x{h}+{x}+{y}")
        ico = _garantir_ico()
        try:
            if ico:
                self.iconbitmap(str(ico))
        except Exception:
            pass

        self._montar()
        self.protocol("WM_DELETE_WINDOW", self.esconder)
        core.set_ui(Ponte(self.q))

        self._iniciar_tray()
        threading.Thread(target=self._aquecer_cpu, daemon=True).start()
        threading.Thread(target=self._escutar_instancias, daemon=True).start()
        threading.Thread(target=core.loop, daemon=True).start()
        threading.Thread(target=self._carregar_voz, daemon=True).start()
        self.escrever("SISTEMA", 'Estou aqui. Fale "Delta" ou Ctrl+Alt+D, ou escreva abaixo.')
        self.after(40, self._tick)
        if minimizado:
            self.withdraw()
        self.after(900, self._primeira_vez)

    # ---------- construção ----------
    def _montar(self):
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        esq = tk.Frame(self, bg=PANEL, width=330)
        esq.grid(row=0, column=0, sticky="ns")
        esq.pack_propagate(False)

        # rodapé primeiro: garante o espaço dele mesmo em telas baixas
        baixo = tk.Frame(esq, bg=PANEL)
        baixo.pack(side="bottom", fill="x", padx=24, pady=(0, 14))
        self.var_auto = tk.BooleanVar(value=autostart_ativo())
        tk.Checkbutton(baixo, text="Iniciar com o Windows", variable=self.var_auto, command=self._toggle_auto,
                       bg=PANEL, fg=MUTED, selectcolor=CARD, bd=0, activebackground=PANEL,
                       activeforeground=TXT, font=("Segoe UI", 9)).pack(anchor="w", pady=(0, 6))
        linha = tk.Frame(baixo, bg=PANEL)
        linha.pack(fill="x")
        Botao(linha, "👥 Contatos", lambda: Contatos(self), altura=36, largura=130).pack(
            side="left", expand=True, fill="x", padx=(0, 4))
        Botao(linha, "⚙ Configurações", lambda: Configuracoes(self), altura=36, largura=130).pack(
            side="left", expand=True, fill="x", padx=(4, 0))
        linha2 = tk.Frame(baixo, bg=PANEL)
        linha2.pack(fill="x", pady=(4, 0))
        Botao(linha2, "📄 Contratos", lambda: Contratos(self), altura=36, largura=130).pack(
            side="left", expand=True, fill="x", padx=(0, 4))
        Botao(linha2, "🎯 Treino", lambda: Treino(self), altura=36, largura=130).pack(
            side="left", expand=True, fill="x", padx=(4, 0))
        Botao(baixo, "🧠 Mente (memória, agenda e rotinas)", lambda: Mente(self), altura=34,
              largura=280).pack(fill="x", pady=(4, 0))

        topo_esq = tk.Frame(esq, bg=PANEL)
        topo_esq.pack(fill="x", padx=22, pady=(16, 0))
        tk.Label(topo_esq, text="▲ DELTA", bg=PANEL, fg=ACC, font=(MONO, 22, "bold")).pack(side="left")
        self.lbl_hora = tk.Label(topo_esq, text="", bg=PANEL, fg=TXT, font=(MONO, 13, "bold"))
        self.lbl_hora.pack(side="right")
        sub_esq = tk.Frame(esq, bg=PANEL)
        sub_esq.pack(fill="x", padx=24)
        tk.Label(sub_esq, text="ASSISTENTE PESSOAL // SISTEMA TÁTICO", bg=PANEL, fg=MUTED,
                 font=(MONO, 8)).pack(side="left")
        self.lbl_data = tk.Label(sub_esq, text="", bg=PANEL, fg=MUTED, font=(MONO, 8))
        self.lbl_data.pack(side="right")

        self.canvas = tk.Canvas(esq, width=300, height=250, bg=PANEL, highlightthickness=0)
        self.canvas.pack(pady=(4, 0))
        self.lbl_estado = tk.Label(esq, text="", bg=PANEL, fg=ACC, font=(MONO, 13, "bold"))
        self.lbl_estado.pack()
        self.lbl_dica = tk.Label(esq, text="", bg=PANEL, fg=MUTED, font=(MONO, 8))
        self.lbl_dica.pack(pady=(0, 6))
        self.lbl_ia = tk.Label(esq, text="", bg=CARD, fg=MUTED, font=(MONO, 9), padx=12, pady=3)
        self.lbl_ia.pack(pady=(0, 6))
        self.telemetria = tk.Canvas(esq, width=280, height=44, bg=PANEL, highlightthickness=0)
        self.telemetria.pack(pady=(0, 8))

        bt = tk.Frame(esq, bg=PANEL)
        bt.pack(fill="x", padx=24)
        Botao(bt, "🎙  Falar agora", core.ativar_agora, cor=PRIMARIO, hover=PRIMARIO_H,
              altura=38, largura=280).pack(fill="x", pady=2)
        self.btn_mudo = Botao(bt, "🔇  Silenciar microfone", core.alternar_mudo, altura=38, largura=280)
        self.btn_mudo.pack(fill="x", pady=2)
        par = tk.Frame(bt, bg=PANEL)
        par.pack(fill="x", pady=2)
        Botao(par, "⏹ Parar fala", core.parar_fala, altura=38, largura=130).pack(
            side="left", expand=True, fill="x", padx=(0, 4))
        Botao(par, "↩ Desfazer", lambda: core.executar_texto("desfaz a última alteração"),
              altura=38, largura=130).pack(side="left", expand=True, fill="x", padx=(4, 0))
        self.btn_modo = Botao(bt, "", self._ciclar_modo, altura=38, largura=280)
        self.btn_modo.pack(fill="x", pady=2)

        dir_ = tk.Frame(self, bg=BG)
        dir_.grid(row=0, column=1, sticky="nsew", padx=(16, 16), pady=14)
        dir_.rowconfigure(2, weight=1)
        dir_.columnconfigure(0, weight=1)

        topo = tk.Frame(dir_, bg=BG)
        topo.grid(row=0, column=0, sticky="ew")
        tk.Label(topo, text="Conversa", bg=BG, fg=TXT, font=("Segoe UI", 14, "bold")).pack(side="left")
        Botao(topo, "Limpar", self._limpar, altura=28, largura=70, raio=10, fonte=("Segoe UI", 9)).pack(side="right")
        Botao(topo, "?", lambda: Dicas(self, sempre=True), altura=28, largura=34, raio=10,
              fonte=("Segoe UI", 12, "bold")).pack(side="right", padx=(0, 8))

        chips = tk.Frame(dir_, bg=BG)
        chips.grid(row=1, column=0, sticky="ew", pady=(8, 8))
        for rotulo, cmd in ATALHOS_RAPIDOS:
            Botao(chips, rotulo, lambda c=cmd: core.executar_texto(c), altura=30, largura=104, raio=14,
                  fonte=("Segoe UI", 9)).pack(side="left", padx=(0, 6))

        quadro = tk.Frame(dir_, bg=BG)
        quadro.grid(row=2, column=0, sticky="nsew")
        quadro.rowconfigure(0, weight=1)
        quadro.columnconfigure(0, weight=1)
        self.chat = tk.Text(quadro, bg=BG, bd=0, highlightthickness=0, wrap="word", state="disabled",
                            cursor="arrow", padx=4, pady=4, spacing1=2, spacing3=2)
        self.chat.grid(row=0, column=0, sticky="nsew")
        barra = tk.Scrollbar(quadro, command=self.chat.yview, width=10, bg=PANEL, troughcolor=BG, bd=0,
                             relief="flat")
        barra.grid(row=0, column=1, sticky="ns")
        self.chat.configure(yscrollcommand=barra.set)
        self.chat.tag_configure("direita", justify="right")
        self.chat.tag_configure("esquerda", justify="left")
        self.chat.tag_configure("sis", foreground=MUTED, font=(MONO, 9), justify="center")
        self.chat.tag_configure("acao", foreground=WARN, font=(MONO, 9), justify="center")
        self.chat.tag_configure("erro", foreground=BAD, font=(MONO, 9), justify="center")

        barra_in = tk.Frame(dir_, bg=CARD, padx=10, pady=8)
        barra_in.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        Botao(barra_in, "📎", self._anexar, altura=34, largura=40, raio=12).pack(side="left")
        self.entrada = tk.Entry(barra_in, bg=CARD, fg=TXT, insertbackground=ACC, bd=0, relief="flat",
                                font=(MONO, 11), highlightthickness=0)
        self.entrada.pack(side="left", fill="x", expand=True, ipady=6, padx=(8, 8))
        self.entrada.bind("<Return>", lambda e: self._enviar())
        Botao(barra_in, "Enviar ➤", self._enviar, cor=PRIMARIO, hover=PRIMARIO_H, altura=34,
              largura=90, raio=12).pack(side="right")
        self.entrada.focus_set()

    # ---------- chat ----------
    def escrever(self, quem, texto):
        if isinstance(texto, (list, tuple)):
            for linha in texto:
                self.escrever(quem, linha)
            return
        c = self.chat
        c.configure(state="normal")
        if quem in ("VOCÊ", "DELTA"):
            usuario = quem == "VOCÊ"
            bg = _mix(ACC, BG, 0.80) if usuario else CARD
            fr = tk.Frame(c, bg=bg, padx=14, pady=8, highlightthickness=1,
                          highlightbackground=_mix(ACC, BG, 0.30 if usuario else 0.60))
            tk.Label(fr, text="VOCÊ ▸" if usuario else "DELTA ▸", bg=bg, fg=MUTED if usuario else ACC,
                     font=(MONO, 8, "bold"), anchor="w").pack(anchor="w")
            wl = max(240, int(c.winfo_width() * 0.62)) if c.winfo_width() > 100 else 420
            lbl = tk.Label(fr, text="" if not usuario else texto, bg=bg, fg=TXT,
                           wraplength=wl, justify="left", font=(MONO, 10))
            lbl.pack(anchor="w")
            tk.Label(fr, text=datetime.now().strftime("%H:%M:%S"), bg=bg, fg=MUTED,
                     font=(MONO, 7), anchor="e").pack(anchor="e")
            inicio = c.index("end-1c")
            c.window_create("end", window=fr, padx=8, pady=4)
            c.insert("end", "\n")
            c.tag_add("direita" if usuario else "esquerda", inicio, "end-1c")
            self._ligar_eventos(fr, texto)
            self.linhas.append(fr)
            if not usuario:
                self.anim.append([lbl, texto, 0])      # efeito de digitação
        else:
            tag = {"AÇÃO": "acao", "ERRO": "erro"}.get(quem, "sis")
            prefixo = {"AÇÃO": "» ", "ERRO": "⚠ "}.get(quem, "// ")
            c.insert("end", prefixo + texto + "\n", tag)
            self.linhas.append(None)
        if len(self.linhas) > 200:
            velho = self.linhas.pop(0)
            if velho is not None:
                self.anim = [a for a in self.anim if a[0].master is not velho]
                velho.destroy()
            c.delete("1.0", "2.0")
        c.configure(state="disabled")
        c.after_idle(lambda: c.see("end"))

    def _ligar_eventos(self, w, texto):
        w.bind("<MouseWheel>", lambda e: self.chat.yview_scroll(int(-e.delta / 120), "units"))
        w.bind("<Button-3>", lambda e: self._copiar(texto))
        for f in w.winfo_children():
            self._ligar_eventos(f, texto)

    def _copiar(self, texto):
        self.clipboard_clear()
        self.clipboard_append(texto)
        self.lbl_dica.configure(text="texto copiado")

    def _animar(self):
        if not self.anim:
            return
        for item in list(self.anim):
            lbl, texto, pos = item
            pos = min(len(texto), pos + max(2, len(texto) // 45))
            item[2] = pos
            try:
                lbl.configure(text=texto[:pos])
            except tk.TclError:
                self.anim.remove(item)
                continue
            if pos >= len(texto):
                self.anim.remove(item)
        self.chat.see("end")

    def _limpar(self):
        core.limpar_historico()
        self.anim.clear()
        self.chat.configure(state="normal")
        for f in self.linhas:
            if f is not None:
                f.destroy()
        self.linhas.clear()
        self.chat.delete("1.0", "end")
        self.chat.configure(state="disabled")

    # ---------- ações ----------
    def _enviar(self):
        t = self.entrada.get().strip()
        if t:
            self.entrada.delete(0, "end")
            core.executar_texto(t)

    def _anexar(self):
        caminho = filedialog.askopenfilename(parent=self, title="Escolha um arquivo para o Delta")
        if caminho:
            self.entrada.insert("end", f' "{caminho}" ')
            self.entrada.focus_set()

    def _ciclar_modo(self):
        atual = core.CFG.get("modo_permissao", "equilibrado")
        novo = MODOS[(MODOS.index(atual) + 1) % len(MODOS)] if atual in MODOS else "equilibrado"
        if novo == "total" and not messagebox.askyesno(
                "Delta", "No modo TOTAL o Delta deixa de pedir confirmação: ele poderá apagar arquivos e "
                          "executar programas por conta própria.\n\nAtivar mesmo assim?", parent=self,
                icon="warning", default="no"):
            novo = MODOS[0]
        core.salvar_config({"modo_permissao": novo})
        self.escrever("SISTEMA", f"{MODO_ROTULO[novo]}: {MODO_DESC[novo]}")

    def _toggle_auto(self):
        autostart_definir(self.var_auto.get())
        self.escrever("SISTEMA", "Início com o Windows " + ("ativado." if self.var_auto.get() else "desativado."))

    def _primeira_vez(self):
        """Sem nenhuma IA configurada: abre a janela que pede a chave (só uma vez por execução)."""
        if getattr(self, "_ja_perguntou_chave", False):
            return
        self._ja_perguntou_chave = True
        try:
            if core.precisa_de_chave():
                self.mostrar()
                BoasVindas(self)
            elif core.CFG.get("mostrar_dicas", True):
                self.mostrar()
                Dicas(self)
        except Exception as e:
            self.escrever("ERRO", f"Não consegui abrir a configuração inicial: {e}")

    def atualizar_rodape(self):
        self._ia_txt = None          # força o chip da IA a ser redesenhado

    def _carregar_voz(self):
        try:
            core.carregar_modelo()
        except Exception as e:
            core.ui.log("ERRO", f"Falha ao carregar o reconhecimento de voz: {e}")
            core.ui.estado("erro")
            return
        if not self.minimizado and core.CFG.get("saudacao_ao_iniciar", True):
            core.falar(f"Delta online. Todos os sistemas operacionais. Aguardando ordens, {core.S}.")

    def mostrar(self):
        self.deiconify()
        self.lift()
        self.focus_force()

    def esconder(self):
        if self.tray:
            self.withdraw()
            if not self._avisou_bandeja:
                self._avisou_bandeja = True
                self._notificar("Delta", "Continuo rodando na bandeja. Clique no ícone para abrir.")
        else:
            self.sair()

    def sair(self):
        core.PARAR.set()
        core.parar_fala()
        try:
            if self.tray:
                self.tray.stop()
        except Exception:
            pass
        try:
            self.destroy()
        finally:
            os._exit(0)

    def _notificar(self, titulo, texto):
        try:
            if self.tray:
                self.tray.notify(texto, titulo)
        except Exception:
            pass

    # ---------- bandeja do sistema ----------
    def _iniciar_tray(self):
        try:
            import pystray
        except Exception as e:
            print(f"(sem ícone na bandeja: {e})")
            return
        put = lambda c: (lambda icon, item: self.q.put(("cmd", c)))
        menu = pystray.Menu(
            pystray.MenuItem("Abrir Delta", put("mostrar"), default=True),
            pystray.MenuItem("Falar agora", put("falar")),
            pystray.MenuItem("Silenciar microfone", put("mudo"), checked=lambda item: core.MUDO.is_set()),
            pystray.MenuItem("Iniciar com o Windows", put("autostart"), checked=lambda item: autostart_ativo()),
            pystray.MenuItem("Sair", put("sair")),
        )
        try:
            self.tray = pystray.Icon("Delta", _icone_pil(64), "Delta", menu)
            self.tray.run_detached()
        except Exception as e:
            print(f"(falha ao criar o ícone da bandeja: {e})")
            self.tray = None

    def _escutar_instancias(self):
        while True:
            try:
                conn, _ = self.trava.accept()
                conn.close()
                self.q.put(("cmd", "mostrar"))
            except Exception:
                return

    # ---------- atualização da tela ----------
    def _tick(self):
        try:
            for _ in range(60):
                item = self.q.get_nowait()
                tipo = item[0]
                if tipo == "estado":
                    self.estado = item[1]
                elif tipo == "log":
                    self.escrever(item[1], item[2])
                elif tipo == "nivel":
                    self.nivel = item[1]
                elif tipo == "notif":
                    self._notificar(item[1], item[2])
                elif tipo == "dialogo":
                    _, pergunta, ev, res = item
                    self.mostrar()
                    res["ok"] = messagebox.askyesno("Delta - confirmação", pergunta, parent=self)
                    ev.set()
                elif tipo == "cmd":
                    c = item[1]
                    if c == "mostrar":
                        self.mostrar()
                    elif c == "mudo":
                        core.alternar_mudo()
                    elif c == "falar":
                        core.ativar_agora()
                    elif c == "autostart":
                        autostart_definir(not autostart_ativo())
                        self.var_auto.set(autostart_ativo())
                    elif c == "sair":
                        self.sair()
                        return
        except queue.Empty:
            pass

        mudo = core.MUDO.is_set()
        if mudo != self._mudo_vis:
            self._mudo_vis = mudo
            if mudo:
                self.btn_mudo.definir("🎙  Ativar microfone", cor="#7f1d1d", hover="#991b1b")
            else:
                self.btn_mudo.definir("🔇  Silenciar microfone", cor=CARD2, hover=HOVER)
        modo = core.CFG.get("modo_permissao", "equilibrado")
        if modo != self._modo_vis:
            self._modo_vis = modo
            cor, hov = MODO_COR.get(modo, (CARD2, HOVER))
            self.btn_modo.definir(MODO_ROTULO.get(modo, f"🛡 {modo}"), cor=cor, hover=hov)
        if core.STATUS_IA != self._ia_txt:
            self._ia_txt = core.STATUS_IA
            cor = OK if "✔" in self._ia_txt else BAD if "✖" in self._ia_txt else MUTED
            self.lbl_ia.configure(text="IA: " + self._ia_txt.replace("IA: ", ""), fg=cor)
        self._animar()
        self._ciclo += 1
        if self._ciclo % 25 == 1:
            self._telemetria()
        self._desenhar()
        self.after(40, self._tick)

    @staticmethod
    def _aquecer_cpu():
        try:
            core._cpu_percent()
        except Exception:
            pass

    def _telemetria(self):
        """Relógio e barras de CPU/RAM (1 vez por segundo)."""
        agora = datetime.now()
        self.lbl_hora.configure(text=agora.strftime("%H:%M:%S"))
        self.lbl_data.configure(text=agora.strftime("%d/%m/%Y"))
        t = core.status_sistema()
        c = self.telemetria
        c.delete("all")
        for linha, (nome, pct) in enumerate((("CPU", t["cpu"]), ("RAM", t["ram"][0] if t["ram"] else None))):
            y = 11 + linha * 22
            c.create_text(0, y, text=nome, anchor="w", fill=MUTED, font=(MONO, 8, "bold"))
            c.create_rectangle(36, y - 5, 214, y + 5, outline=_mix(ACC, PANEL, 0.55), fill=PANEL)
            if pct is None:
                c.create_text(250, y, text="--", fill=MUTED, font=(MONO, 8))
                continue
            cor = BAD if pct > 92 else WARN if pct > 80 else ACC
            c.create_rectangle(37, y - 4, 37 + 176 * min(pct, 100) / 100, y + 4, outline="", fill=cor)
            c.create_text(222, y, text=f"{pct:3.0f}%", anchor="w", fill=cor, font=(MONO, 8, "bold"))

    @staticmethod
    def _tri(cx, cy, r, rot=0.0):
        pts = []
        for a in (-90, 30, 150):
            t = math.radians(a + rot)
            pts += [cx + r * math.cos(t), cy + r * math.sin(t)]
        return pts

    def _desenhar(self):
        c = self.canvas
        c.delete("all")
        cx, cy = 150, 125
        est = self.estado
        cor = CORES.get(est, ACC)
        self.lbl_estado.configure(text=f"[ {TEXTOS.get(est, est)} ]", fg=cor)
        if est == "ocioso":
            dica = f'diga "delta" ou {core.CFG.get("hotkey_falar", "ctrl+alt+d").upper()}'
        else:
            dica = {"conversa": 'sem precisar dizer "delta"', "mudo": "microfone desligado",
                    "carregando": "na 1ª vez baixa o modelo de voz"}.get(est, "")
        if dica or self.lbl_dica.cget("text") != "texto copiado":
            self.lbl_dica.configure(text=dica)
        self.fase += 0.06
        self.nivel_suave += (self.nivel - self.nivel_suave) * 0.35
        f, ns = self.fase, self.nivel_suave
        dim = lambda t: _mix(cor, PANEL, t)

        # colchetes de HUD nos cantos e mira
        for x, y, dx, dy in ((4, 4, 1, 1), (296, 4, -1, 1), (4, 246, 1, -1), (296, 246, -1, -1)):
            c.create_line(x, y, x + dx * 16, y, fill=dim(0.35), width=2)
            c.create_line(x, y, x, y + dy * 16, fill=dim(0.35), width=2)
        for a, b, d_, e in ((cx - 120, cy, cx - 100, cy), (cx + 100, cy, cx + 120, cy),
                            (cx, cy - 120, cx, cy - 100), (cx, cy + 100, cx, cy + 120)):
            c.create_line(a, b, d_, e, fill=dim(0.7))

        # anel de marcas com brilho que gira
        giro = (f * 0.12) % 1.0
        for i in range(72):
            ang = 2 * math.pi * i / 72 - math.pi / 2
            brilho = ((i / 72) - giro) % 1.0 < 0.06
            longo = i % 6 == 0
            l = 8 if longo else 4
            x1, y1 = cx + math.cos(ang) * 104, cy + math.sin(ang) * 104
            x2, y2 = cx + math.cos(ang) * (104 + l), cy + math.sin(ang) * (104 + l)
            c.create_line(x1, y1, x2, y2, fill=cor if brilho else dim(0.45 if longo else 0.72),
                          width=2 if longo else 1)

        # arcos giratórios
        vel = 2.2 if est in ("pensando", "carregando") else 0.6
        for k, (rad, ext, w, sent) in enumerate(((94, 64, 2, 1), (86, 34, 2, -1), (78, 90, 1, 1))):
            ini = (f * vel * 57 * sent + k * 140) % 360
            c.create_arc(cx - rad, cy - rad, cx + rad, cy + rad, start=ini, extent=ext,
                         style="arc", outline=cor, width=w)

        # barras de áudio
        n, r0 = 48, 54
        for i in range(n):
            ang = 2 * math.pi * i / n - math.pi / 2
            if est == "ouvindo":
                comp = 4 + 20 * ns * (0.45 + 0.55 * abs(math.sin(i * 0.7 + f * 3)))
            elif est == "falando":
                comp = 5 + 14 * abs(math.sin(f * 3 + i * 0.5))
            elif est in ("pensando", "carregando"):
                comp = 3 + 16 * max(0.0, math.cos(ang - f * 1.6)) ** 6
            elif est in ("mudo", "erro"):
                comp = 3
            else:
                comp = 3 + 2 * math.sin(f * 0.9 + i * 0.4)
            c.create_line(cx + math.cos(ang) * r0, cy + math.sin(ang) * r0,
                          cx + math.cos(ang) * (r0 + comp), cy + math.sin(ang) * (r0 + comp),
                          fill=dim(0.15 if comp > 9 else 0.5), width=3, capstyle="round")

        # triângulo Δ central
        if est == "ouvindo":
            r = 34 + 10 * ns
        elif est == "falando":
            r = 36 + 4 * math.sin(f * 3)
        else:
            r = 34 + 2 * math.sin(f * 0.8)
        rot = (f * 40) % 360 if est in ("pensando", "carregando") else 0
        c.create_polygon(self._tri(cx, cy + 4, r, rot), outline=cor, fill=dim(0.88), width=3)
        c.create_polygon(self._tri(cx, cy + 4, r * 0.62, -rot), outline=dim(0.35), fill=dim(0.72), width=2)
        c.create_polygon(self._tri(cx, cy + 4, r * 0.26, rot), outline="", fill=cor)


def _migrar_atalhos():
    """Quem usava o Jarvis no início do Windows passa a usar o Delta, sem ficar com dois."""
    antigo = _atalho_inicio().with_name("Jarvis.lnk")
    if antigo.exists():
        try:
            antigo.unlink()
        except OSError:
            pass
        autostart_definir(True)


def main():
    try:  # nitidez em telas com escala (125%, 150%...)
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Delta.Assistente.1")  # ícone na barra de tarefas
    except Exception:
        pass
    _migrar_atalhos()
    trava = _travar_instancia()
    if trava is None:
        # já existe um Delta rodando: manda ele aparecer em vez de sair calado
        _avisar_instancia_existente()
        _mostrar_instancia_existente()
        return
    App("--minimizado" in sys.argv, trava).mainloop()


if __name__ == "__main__":
    main()
