"""
DELTA MOBILE - assistente pessoal para Android
==============================================

Mesmo cerebro do Delta do PC (delta_core.py), interface feita para o celular:
voz, lembretes, localizacao, contatos, bateria, lanterna, compartilhar.

Roda no PC para testar (janela pequena) e no Android com Buildozer.
"""

import json
import os
import platform
import re
import sys
import threading
import time
import webbrowser
from datetime import datetime, timedelta
from pathlib import Path

# ------------------------------------------------------------------
# onde ficam os arquivos do app
# ------------------------------------------------------------------

def _pasta_app():
    """No Android, os dados vao para a pasta privada do app."""
    if platform.system() == "Android":
        try:
            from android.storage import app_storage_path          # type: ignore
            p = Path(app_storage_path())
        except Exception:
            p = Path("/data/data/org.delta.assistente/files")
    else:
        p = Path(__file__).resolve().parent / "dados"
    p.mkdir(parents=True, exist_ok=True)
    return p


PASTA = _pasta_app()
CONFIG_PATH = PASTA / "config.json"
HIST_PATH = PASTA / "historico.json"
MEM_PATH = PASTA / "memory.json"
AGENDA_PATH = PASTA / "agenda.json"

NO_ANDROID = platform.system() != "Android"


def _ler_json(caminho, padrao):
    try:
        return json.loads(Path(caminho).read_text(encoding="utf-8"))
    except Exception:
        return padrao


def _gravar_json(caminho, dados):
    try:
        Path(caminho).write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


# ------------------------------------------------------------------
# cerebro: usa o delta_core quando existe, senao o cerebro minimo
# ------------------------------------------------------------------

class Cerebro:
    """Conversa com a IA (Groq) e guarda memoria, historico e agenda."""

    PROVEDORES = {
        "groq": {"rotulo": "Groq", "base": "https://api.groq.com/openai/v1",
                 "modelo": "openai/gpt-oss-120b", "site": "console.groq.com/keys"},
        "gemini": {"rotulo": "Gemini", "base": "https://generativelanguage.googleapis.com/v1beta/openai",
                   "modelo": "gemini-2.5-flash", "site": "aistudio.google.com/apikey"},
    }

    def __init__(self):
        self.cfg = _ler_json(CONFIG_PATH, {})
        self.hist = _ler_json(HIST_PATH, [])
        self.mem = _ler_json(MEM_PATH, {"perfil": {}, "fatos": []})
        self.agenda = _ler_json(AGENDA_PATH, [])
        self.ultima_erro = ""

    # ---------- configuração ----------
    def salvar_cfg(self, **kwargs):
        self.cfg.update(kwargs)
        _gravar_json(CONFIG_PATH, self.cfg)

    def chave(self):
        return (self.cfg.get("groq_api_key") or "").strip()

    def tem_chave(self):
        return bool(self.chave())

    def nome_usuario(self):
        return (self.cfg.get("nome_usuario") or "").strip() or "chefe"

    def tratamento(self):
        return (self.cfg.get("tratamento") or "").strip() or self.nome_usuario()

    # ---------- memória ----------
    def lembrar(self, fato):
        fato = (fato or "").strip()
        if not fato:
            return "Não entendi o que devo lembrar."
        hoje = datetime.now().strftime("%Y-%m-%d")
        self.mem.setdefault("fatos", [])
        self.mem["fatos"].append(f"{hoje}||{fato}")
        self.mem["fatos"] = self.mem["fatos"][-300:]
        _gravar_json(MEM_PATH, self.mem)
        return f"Anotado: {fato}"

    def esquecer(self, termo):
        termo = (termo or "").strip().lower()
        fatos = self.mem.get("fatos", [])
        antes = len(fatos)
        self.mem["fatos"] = [f for f in fatos if termo not in f.lower()]
        _gravar_json(MEM_PATH, self.mem)
        apagados = antes - len(self.mem["fatos"])
        return f"Esqueci {apagados} coisa(s)." if apagados else "Não achei nada com esse assunto."

    def memoria_texto(self):
        fatos = self.mem.get("fatos", [])
        if not fatos:
            return "Minha memória está vazia."
        linhas = []
        for f in fatos[-20:]:
            if "||" in f:
                d, t = f.split("||", 1)
                linhas.append(f"- {t}")
            else:
                linhas.append(f"- {f}")
        return "O que eu lembro:\n" + "\n".join(linhas)

    def _contexto(self):
        partes = [f"Você é o Delta, assistente pessoal no celular do usuário, chamado(a) "
                  f"'{self.tratamento()}'. Fale em português do Brasil, de forma direta e amigável, "
                  f"em no máximo 3 frases (é uma tela de celular). Nunca use markdown."]
        fatos = self.mem.get("fatos", [])[-8:]
        if fatos:
            partes.append("O que você lembra do usuário:\n" + "\n".join(
                f"- {f.split('||', 1)[-1]}" for f in fatos))
        agora = datetime.now()
        partes.append(f"Agora é {agora.strftime('%A, %d/%m/%Y %H:%M')}.")
        partes.append("Quando o usuário pedir um lembrete, avise que você já anotou.")
        return "\n\n".join(partes)

    # ---------- conversa ----------
    def responder(self, texto):
        """Devolve a resposta da IA (texto) para a fala do usuário."""
        texto = (texto or "").strip()
        if not texto:
            return ""
        if not self.tem_chave():
            return ("Preciso da sua chave da IA para conversar. Toque no botão de engrenagem e cole a "
                    "chave gratuita da Groq (console.groq.com/keys).")

        # atalhos que não precisam da IA
        rapido = self._atalho_local(texto)
        if rapido is not None:
            self._registrar(texto, rapido)
            return rapido

        msgs = [{"role": "system", "content": self._contexto()}]
        msgs += self.hist[-12:]
        msgs.append({"role": "user", "content": texto})
        try:
            import requests
            prov = self.PROVEDORES["groq"]
            r = requests.post(prov["base"] + "/chat/completions",
                              headers={"Authorization": f"Bearer {self.chave()}"},
                              json={"model": self.cfg.get("modelo") or prov["modelo"],
                                    "messages": msgs, "temperature": 0.5, "max_tokens": 500},
                              timeout=45)
            if r.status_code in (401, 403):
                self.ultima_erro = "chave recusada"
                return "A chave da IA foi recusada. Confira em Configurações."
            r.raise_for_status()
            resp = r.json()["choices"][0]["message"]["content"].strip()
        except Exception as e:
            self.ultima_erro = str(e)[:120]
            return "Não consegui falar com a IA agora. Confira a internet e tente de novo."
        self._registrar(texto, resp)
        return resp

    def _registrar(self, pergunta, resposta):
        self.hist.append({"role": "user", "content": pergunta})
        self.hist.append({"role": "assistant", "content": resposta})
        self.hist = self.hist[-60:]
        _gravar_json(HIST_PATH, self.hist)

    def _atalho_local(self, texto):
        """Coisas simples resolvidas no próprio celular, sem gastar IA."""
        n = texto.lower().strip()
        if re.fullmatch(r"(que horas (são|sao)|horas|hora)", n):
            return "Agora são " + datetime.now().strftime("%H:%M") + "."
        if re.search(r"que dia (é|e) hoje|data de hoje", n):
            dias = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
            h = datetime.now()
            return f"Hoje é {dias[h.weekday()]}, {h.strftime('%d/%m/%Y')}."
        m = re.search(r"(lembr\w*|anot\w*)\s+(?:de\s+|que\s+)?(.+)", n)
        if m:
            fato = m.group(2).strip()
            quando, texto_limpo = self.interpretar_quando(fato)
            if quando:
                self.criar_lembrete(texto_limpo, quando.strftime("%Y-%m-%d %H:%M"))
                dias = {0: "segunda", 1: "terça", 2: "quarta", 3: "quinta", 4: "sexta",
                        5: "sábado", 6: "domingo"}
                return (f"Anotado: {texto_limpo}, {dias[quando.weekday()]} "
                        f"{quando.strftime('%d/%m')} às {quando.strftime('%H:%M')}.")
            self.criar_lembrete(fato)
            return f"Anotado: {fato}. Vou te avisar na hora."
        m = re.search(r"(?:liga|ligar|chama|chamar)\s+(?:para\s+|o\s+|a\s+)?(.+)", n)
        if m:
            alvo = m.group(1).strip()
            if re.fullmatch(r"[\d\s()+\-]{6,}", alvo):
                return Celular.ligar(alvo)
            achado = Celular.achar_contato(alvo)
            if achado:
                return Celular.ligar(achado[1])
            return f"Não achei '{alvo}' nos seus contatos."

        m = re.search(r"(?:manda|mandar|envia|enviar|compartilha|compartilhar)\s+(.+)", n)
        if m:
            Celular.compartilhar(m.group(1).strip(), "Delta")
            return "Abrindo o compartilhamento."

        if re.search(r"(o que|quais).*(tenho|tem).*(hoje|agenda|dia)", n):
            itens = self.agenda_do_dia()
            if not itens:
                return "Nada marcado para hoje."
            return "Hoje: " + "; ".join(f"{i['quando'][11:]} {i['texto']}" for i in itens)
        if re.search(r"o que (voce )?(lembra|sabe)", n):
            return self.memoria_texto()
        return None

    # ---------- lembretes ----------
    def interpretar_quando(self, frase):
        """Transforma 'amanhã às 9', 'hoje 20h', 'em 30 minutos' em data/hora.
        Devolve (datetime, texto_do_lembrete_sem_a_data) ou (None, frase)."""
        n = frase.lower().strip()
        agora = datetime.now()
        alvo = None

        # "em 30 minutos", "em 2 horas"
        m = re.search(r"\bem\s+(\d{1,3})\s*(minutos?|mins?|horas?|h)\b", n)
        if m:
            qtd = int(m.group(1)) * (60 if m.group(2).startswith("h") else 1)
            alvo = agora + timedelta(minutes=qtd)

        # "às 9", "20h", "9:30"
        if alvo is None:
            m = re.search(r"\b(\d{1,2})\s*(?:[:h]\s*(\d{2}))?\s*(?:h|horas)?\b", n)
            if m and ("as " in n or "às " in n or "h" in n or ":" in n):
                h, mi = int(m.group(1)), int(m.group(2) or 0)
                if 0 <= h <= 23 and 0 <= mi <= 59:
                    dia = agora.date()
                    if "depois de amanh" in n:
                        dia += timedelta(days=2)
                    elif "amanh" in n:
                        dia += timedelta(days=1)
                    alvo = datetime.combine(dia, datetime.min.time()).replace(hour=h, minute=mi)
                    if alvo < agora and "amanh" not in n and "hoje" not in n:
                        alvo += timedelta(days=1)

        if alvo is None:
            return None, frase

        limpo = n
        limpo = re.sub(r"\bem\s+\d{1,3}\s*(minutos?|mins?|horas?|h)\b", "", limpo)
        limpo = re.sub(r"\b(depois de amanh[ãa]|amanh[ãa]|hoje)\b", "", limpo)
        limpo = re.sub(r"\b(às|as)\s+\d{1,2}([:h]\d{2})?(\s*(h|horas))?", "", limpo)
        limpo = re.sub(r"\b\d{1,2}([:h]\d{2})?\s*(h|horas)\b", "", limpo)
        limpo = re.sub(r"^\s*(de|para|que|o)\s+", "", limpo.strip())
        limpo = re.sub(r"\s{2,}", " ", limpo).strip(" ,.")
        return alvo, (limpo or frase)

    def criar_lembrete(self, texto, quando=None):
        item = {"id": int(time.time() * 1000), "texto": texto,
                "quando": quando or (datetime.now().strftime("%Y-%m-%d %H:%M")), "feito": False}
        self.agenda.append(item)
        _gravar_json(AGENDA_PATH, self.agenda)
        return item

    def lembretes(self):
        return [a for a in self.agenda if not a.get("feito")]

    def agenda_do_dia(self):
        hoje = datetime.now().strftime("%Y-%m-%d")
        return [a for a in self.agenda if not a.get("feito") and a.get("quando", "").startswith(hoje)]

    def concluir(self, item_id):
        for a in self.agenda:
            if a.get("id") == item_id:
                a["feito"] = True
        _gravar_json(AGENDA_PATH, self.agenda)


# ------------------------------------------------------------------
# recursos do celular (no PC viram simulação para testar)
# ------------------------------------------------------------------

class Celular:
    """Tudo que só o celular tem. No PC devolve valores de teste."""

    @staticmethod
    def bateria():
        if NO_ANDROID:
            try:
                import psutil
                b = psutil.sensors_battery()
                if b:
                    return int(b.percent), bool(b.power_plugged)
            except Exception:
                pass
            return 87, False
        try:
            from plyer import battery          # type: ignore
            b = battery.status
            return int(b.get("percentage", 0)), bool(b.get("isCharging", False))
        except Exception:
            return 0, False

    @staticmethod
    def localizacao():
        """Devolve (latitude, longitude) ou None."""
        if NO_ANDROID:
            return None
        try:
            from plyer import gps              # type: ignore
            from android.permissions import request_permissions, Permission   # type: ignore
            request_permissions([Permission.ACCESS_COARSE_LOCATION,
                                 Permission.ACCESS_FINE_LOCATION])
            gps.configure(on_location=lambda **kw: _gps_guardar(kw),
                          on_status=lambda *a: None)
            gps.start(minTime=1000, minDistance=1)
            time.sleep(2)
            gps.stop()
            return _GPS.get("pos")
        except Exception:
            return None

    @staticmethod
    def notificar(titulo, texto):
        if NO_ANDROID:
            print(f"[notificação] {titulo}: {texto}")
            return
        try:
            from plyer import notification   # type: ignore
            notification.notify(title=titulo, message=texto, timeout=10)
        except Exception:
            pass

    @staticmethod
    def vibrar(ms=200):
        if NO_ANDROID:
            return
        try:
            from plyer import vibrator       # type: ignore
            vibrator.vibrate(ms / 1000)
        except Exception:
            pass

    @staticmethod
    def lanterna(ligar=True):
        if NO_ANDROID:
            return "Lanterna: só funciona no celular."
        try:
            from jnius import autoclass      # type: ignore
            Context = autoclass("android.content.Context")
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            ctx = PythonActivity.mActivity.getSystemService(Context.CAMERA_SERVICE)
            cam = ctx.getCameraManager() if hasattr(ctx, "getCameraManager") else None
            if cam is None:
                return "Este celular não deixou acender a lanterna."
            cam.setTorchMode(cam.getCameraIdList()[0], bool(ligar))
            return "Lanterna " + ("acesa." if ligar else "apagada.")
        except Exception:
            return "Não consegui controlar a lanterna neste celular."

    @staticmethod
    def compartilhar(texto, titulo="Delta"):
        """Abre a folha de compartilhamento do Android com um texto."""
        if NO_ANDROID:
            print(f"[compartilhar] {texto}")
            return False
        try:
            from jnius import autoclass, cast      # type: ignore
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Intent = autoclass("android.content.Intent")
            String = autoclass("java.lang.String")
            intent = Intent()
            intent.setAction(Intent.ACTION_SEND)
            intent.putExtra(Intent.EXTRA_TEXT, cast("java.lang.CharSequence", String(texto)))
            intent.setType("text/plain")
            chooser = Intent.createChooser(intent, cast("java.lang.CharSequence", String(titulo)))
            PythonActivity.mActivity.startActivity(chooser)
            return True
        except Exception:
            return False

    @staticmethod
    def contatos():
        """Lista de contatos do celular: [(nome, telefone)]."""
        if NO_ANDROID:
            return [("João (exemplo)", "+55 11 90000-0000"), ("Maria (exemplo)", "+55 11 91111-1111")]
        try:
            from android.permissions import request_permissions, Permission   # type: ignore
            request_permissions([Permission.READ_CONTACTS])
            from jnius import autoclass      # type: ignore
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            ContactsContract = autoclass("android.provider.ContactsContract")
            resolver = PythonActivity.mActivity.getContentResolver()
            projecao = [ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME,
                        ContactsContract.CommonDataKinds.Phone.NUMBER]
            cursor = resolver.query(ContactsContract.CommonDataKinds.Phone.CONTENT_URI,
                                    projecao, None, None, None)
            lista = []
            if cursor:
                while cursor.moveToNext() and len(lista) < 500:
                    nome = cursor.getString(0) or ""
                    fone = cursor.getString(1) or ""
                    if nome and fone:
                        lista.append((nome, fone))
                cursor.close()
            return lista
        except Exception:
            return []

    @staticmethod
    def achar_contato(nome):
        nome = (nome or "").lower().strip()
        if not nome:
            return None
        for n, f in Celular.contatos():
            if nome in n.lower():
                return (n, f)
        return None

    @staticmethod
    def ligar(telefone):
        if NO_ANDROID:
            return f"No celular eu ligaria para {telefone}."
        try:
            from android.permissions import request_permissions, Permission   # type: ignore
            request_permissions([Permission.CALL_PHONE])
            from jnius import autoclass      # type: ignore
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Intent = autoclass("android.content.Intent")
            Uri = autoclass("android.net.Uri")
            numero = "tel:" + re.sub(r"[^0-9+]", "", telefone)
            intent = Intent(Intent.ACTION_DIAL, Uri.parse(numero))
            PythonActivity.mActivity.startActivity(intent)
            return f"Abrindo o telefone para {telefone}."
        except Exception:
            return "Não consegui abrir o telefone."

    @staticmethod
    def abrir_url(url):
        """Abre um site: Intent no Android, navegador no PC."""
        if not NO_ANDROID:
            try:
                webbrowser.open(url)
            except Exception:
                pass
            return
        try:
            from jnius import autoclass, cast      # type: ignore
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Intent = autoclass("android.content.Intent")
            Uri = autoclass("android.net.Uri")
            intent = Intent(Intent.ACTION_VIEW)
            intent.setData(Uri.parse(url))
            PythonActivity.mActivity.startActivity(intent)
        except Exception:
            pass

    @staticmethod
    def tocar(texto):
        """Fala a resposta em voz alta (Android TTS / Windows SAPI)."""
        if NO_ANDROID:
            try:
                import winsound
                winsound.Beep(880, 60)
            except Exception:
                pass
            print("[voz]", texto)
            return
        try:
            from jnius import autoclass      # type: ignore
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Locale = autoclass("java.util.Locale")
            TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
            act = PythonActivity.mActivity

            class _Ouvinte:
                pass

            tts = TextToSpeech(act, None)
            tts.setLanguage(Locale("pt", "BR"))
            tts.speak(texto, TextToSpeech.QUEUE_FLUSH, None, "delta")
        except Exception:
            pass


_GPS = {}


def _gps_guardar(kw):
    try:
        _GPS["pos"] = (float(kw.get("lat")), float(kw.get("lon")))
    except Exception:
        pass



# ==================================================================
# IDENTIDADE VISUAL DO DELTA MOBILE
# ==================================================================
# Verde profundo (quase preto esverdeado), tipografia com tracking largo,
# bordas finas e um halo verde nos elementos ativos. Nada de emoji: só
# símbolos geométricos, que funcionam em qualquer fonte de celular.

FUNDO = (0.020, 0.035, 0.027, 1)          # #050907
SUPERFICIE = (0.043, 0.078, 0.059, 1)     # cartões e painéis
SUPERFICIE_2 = (0.063, 0.110, 0.082, 1)   # cartão mais claro / hover
BORDA = (0.125, 0.216, 0.161, 1)          # linhas finas
VERDE = (0.243, 0.831, 0.435, 1)          # #3ED46F — acento único
VERDE_ESCURO = (0.063, 0.220, 0.125, 1)   # fundo de botão primário
VERDE_CLARO = (0.549, 0.965, 0.678, 1)    # texto de destaque
TEXTO = (0.902, 0.937, 0.910, 1)
TEXTO_SUAVE = (0.541, 0.635, 0.573, 1)
TEXTO_FRACO = (0.353, 0.435, 0.384, 1)
AVISO = (1.000, 0.760, 0.278, 1)
ERRO = (1.000, 0.365, 0.424, 1)

SOMBRA = (0, 0, 0, 0.45)

RAIO = 18          # raio padrão dos cantos
RAIO_PEQUENO = 12


def construir_interface():
    from kivy.animation import Animation
    from kivy.app import App
    from kivy.clock import Clock
    from kivy.core.text import LabelBase
    from kivy.core.window import Window
    from kivy.graphics import Color, Line, Rectangle, RoundedRectangle
    from kivy.metrics import dp, sp
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.button import Button
    from kivy.uix.label import Label
    from kivy.uix.modalview import ModalView
    from kivy.uix.popup import Popup
    from kivy.uix.scrollview import ScrollView
    from kivy.uix.textinput import TextInput
    from kivy.uix.widget import Widget

    # fonte com acentos garantidos em qualquer aparelho
    FONTE = "Roboto"
    try:
        _fonte = os.path.join(os.path.dirname(__file__), "Roboto-Regular.ttf")
        if os.path.exists(_fonte):
            LabelBase.register(name="Delta", fn_regular=_fonte)
            FONTE = "Delta"
    except Exception:
        FONTE = "Roboto"

    Window.clearcolor = FUNDO

    # ------------------------------------------------------------
    # peças de interface
    # ------------------------------------------------------------

    class Cartao(BoxLayout):
        """Superfície com cantos arredondados e borda fina."""

        def __init__(self, cor=SUPERFICIE, borda=BORDA, raio=RAIO, **kw):
            super().__init__(**kw)
            self._raio = dp(raio)
            with self.canvas.before:
                self._cor = Color(*cor)
                self._rect = RoundedRectangle(radius=[self._raio])
                self._cor_borda = Color(*borda)
                self._linha = Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, self._raio))
            self.bind(pos=self._reposicionar, size=self._reposicionar)

        def _reposicionar(self, *a):
            self._rect.pos = self.pos
            self._rect.size = self.size
            self._linha.rounded_rectangle = (self.x, self.y, self.width, self.height, self._raio)

        def mudar_cor(self, cor=None, borda=None):
            if cor:
                self._cor.rgba = cor
            if borda:
                self._cor_borda.rgba = borda

    class Toque(Button):
        """Botão com fundo arredondado. O texto é desenhado pelo próprio canvas
        do botão (assim não há widget por cima que possa ficar escondido)."""

        def __init__(self, texto="", cor=SUPERFICIE_2, cor_texto=TEXTO, raio=RAIO_PEQUENO,
                     tamanho=16, negrito=False, acao=None, **kw):
            texto = kw.pop("text", texto) or texto
            super().__init__(text=texto, **kw)
            self.texto_original = texto
            self.background_normal = ""
            self.background_down = ""
            self.background_color = (0, 0, 0, 0)
            self.color = cor_texto
            self.font_name = FONTE
            self.font_size = sp(tamanho)
            self.bold = negrito
            self._cor = cor
            self._raio = dp(raio)
            with self.canvas.before:
                self._c = Color(*cor)
                self._r = RoundedRectangle(radius=[self._raio])
            self._simbolo = None
            with self.canvas.after:
                self._c_simbolo = Color(*cor_texto)
                self._linhas = []
            self.bind(pos=self._redesenhar, size=self._redesenhar)
            self.bind(pos=lambda *a: self._simbolo and self.desenhar_simbolo(self._simbolo),
                      size=lambda *a: self._simbolo and self.desenhar_simbolo(self._simbolo))
            if acao:
                self.bind(on_release=lambda *a: acao())

        def _redesenhar(self, *a):
            self._r.pos = self.pos
            self._r.size = self.size
            self.canvas.ask_update()

        def mudar_cor(self, cor):
            self._cor = cor
            self._c.rgba = cor

        def desenhar_simbolo(self, tipo):
            """Desenha 'menu' (três traços) ou 'seta' direto no canvas do botão."""
            from kivy.graphics import Line as _Line
            self._simbolo = tipo
            self.canvas.after.remove_group("simbolo")
            if tipo == "menu":
                x, y = self.center_x, self.center_y
                largura, passo = dp(18), dp(6)
                for i in (-1, 0, 1):
                    self.canvas.after.add(_Line(points=[x - largura / 2, y + i * passo,
                                                        x + largura / 2, y + i * passo],
                                                width=1.8, cap="round", group="simbolo"))
            elif tipo == "seta":
                x, y = self.center_x, self.center_y
                a, b2 = dp(6), dp(7)
                self.canvas.after.add(_Line(points=[x - a / 2, y + b2, x + a / 2, y,
                                                    x - a / 2, y - b2],
                                            width=2.0, cap="round", join="round", group="simbolo"))

    class BotaoPrimario(Toque):
        def __init__(self, texto, acao, **kw):
            super().__init__(texto, cor=VERDE_ESCURO, cor_texto=VERDE_CLARO, acao=acao,
                             negrito=True, **kw)

    class Balão(Cartao):
        """Mensagem da conversa."""

        def __init__(self, texto, de_mim=False, **kw):
            cor = SUPERFICIE_2 if de_mim else SUPERFICIE
            borda = VERDE_ESCURO if de_mim else BORDA
            super().__init__(cor=cor, borda=borda, raio=16, orientation="vertical",
                             padding=(dp(14), dp(11)), size_hint_y=None, **kw)
            self.de_mim = de_mim
            self.rotulo = Label(text=texto, color=TEXTO, font_name=FONTE, font_size=sp(15.5),
                                halign="left", valign="top", size_hint_y=None)
            self.rotulo.bind(width=self._ajustar, texture_size=self._ajustar)
            self.add_widget(self.rotulo)
            self.bind(minimum_height=self.setter("height"))
            self._ajustar()

        def _ajustar(self, *a):
            largura = self.width - dp(28) if self.width > dp(50) else dp(220)
            self.rotulo.text_size = (largura, None)
            self.rotulo.texture_update()
            self.rotulo.height = self.rotulo.texture_size[1]

    class Selo(Label):
        """Etiqueta pequena em maiúsculas com tracking (ex.: 'ESCUTANDO')."""

        def __init__(self, texto="", cor=VERDE, **kw):
            super().__init__(text=texto, color=cor, font_name=FONTE, font_size=sp(10.5),
                             bold=True, size_hint_y=None, height=dp(18), **kw)

    class Pulso(Widget):
        """Halo verde que respira enquanto o Delta escuta ou pensa."""

        def __init__(self, **kw):
            super().__init__(**kw)
            self.ativo = False
            with self.canvas:
                self._cor = Color(*VERDE[:3], 0.0)
                self._circulo = Line(circle=(0, 0, 0), width=1.4)
            self._anim = None
            self.bind(pos=self._desenhar, size=self._desenhar)

        def _desenhar(self, *a):
            cx, cy = self.center
            raio = min(self.width, self.height) / 2 - dp(4)
            self._circulo.circle = (cx, cy, raio)

        def ligar(self):
            self.ativo = True
            self._anim = Animation(opacity=1, d=0.6) + Animation(opacity=0.25, d=0.6)
            self._anim.repeat = True
            self._anim.start(self._cor)

        def desligar(self):
            self.ativo = False
            if self._anim:
                self._anim.cancel(self._cor)
            self._cor.a = 0.0

    # ------------------------------------------------------------
    # app
    # ------------------------------------------------------------

    class DeltaApp(App):
        def build(self):
            self.title = "Delta"
            self.cerebro = Cerebro()
            self._gaveta_aberta = False
            self._escuta_ativa = False

            raiz = BoxLayout(orientation="vertical")
            raiz.add_widget(self._cabecalho())
            raiz.add_widget(self._conversa())
            raiz.add_widget(self._barra_digitacao())

            self.gaveta = None
            Clock.schedule_interval(self._relogio, 1)
            Clock.schedule_once(lambda dt: self._avisar_pendencias(), 0.6)
            return raiz

        # ---------------- cabeçalho ----------------
        def _cabecalho(self):
            topo = BoxLayout(size_hint_y=None, height=dp(62), padding=(dp(14), dp(10), dp(14), dp(6)),
                             spacing=dp(10))

            self.btn_menu = Toque(text="III", cor=(0, 0, 0, 0), cor_texto=VERDE, tamanho=16,
                                  negrito=True, size_hint=(None, None), size=(dp(44), dp(44)),
                                  acao=self.abrir_gaveta)
            self.btn_menu.text = ""
            Clock.schedule_once(lambda dt: self.btn_menu.desenhar_simbolo("menu"), 0)
            topo.add_widget(self.btn_menu)

            bloco = BoxLayout(orientation="vertical", spacing=0, size_hint_x=1)
            marca = Label(text="D E L T A", color=VERDE_CLARO, font_name=FONTE, font_size=sp(19),
                          bold=True, halign="left", valign="bottom")
            marca.bind(size=lambda *a: setattr(marca, "text_size", marca.size))
            bloco.add_widget(marca)
            self.lbl_estado = Selo("PRONTO", cor=TEXTO_FRACO, halign="left")
            self.lbl_estado.bind(size=lambda *a: setattr(self.lbl_estado, "text_size", self.lbl_estado.size))
            bloco.add_widget(self.lbl_estado)
            topo.add_widget(bloco)

            self.pulso = Pulso(size_hint=(None, None), size=(dp(40), dp(40)))
            topo.add_widget(self.pulso)

            self.lbl_hora = Label(text="", color=TEXTO_SUAVE, font_name=FONTE, font_size=sp(13),
                                  halign="right", valign="middle", size_hint_x=None, width=dp(56))
            self.lbl_hora.bind(size=lambda *a: setattr(self.lbl_hora, "text_size", self.lbl_hora.size))
            topo.add_widget(self.lbl_hora)

            with topo.canvas.after:
                self._c_linha = Color(*BORDA)
                self._linha = Rectangle()
            topo.bind(pos=lambda *a: self._linha_reposicionar(topo), size=lambda *a: self._linha_reposicionar(topo))
            return topo

        def _linha_reposicionar(self, w):
            self._linha.pos = (w.x, w.y)
            self._linha.size = (w.width, 1)

        # ---------------- conversa ----------------
        def _conversa(self):
            self.scroll = ScrollView(do_scroll_x=False, bar_width=dp(2), bar_color=VERDE_ESCURO,
                                     scroll_type=["bars", "content"])
            self.lista = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None,
                                   padding=(dp(12), dp(12)))
            self.lista.bind(minimum_height=self.lista.setter("height"))
            self.lista.bind(minimum_height=lambda *a: Clock.schedule_once(
                lambda dt: setattr(self.scroll, "scroll_y", 0), 0.02))
            self.scroll.add_widget(self.lista)

            self._balao("Olá. Sou o Delta, seu assistente.\n\nToque em OUVIR e fale, ou escreva abaixo. "
                        "Diga por exemplo: \"me lembra de tomar remédio amanhã às 9\".",
                        de_mim=False)
            return self.scroll

        # ---------------- barra de digitação ----------------
        def _barra_digitacao(self):
            area = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(84),
                             padding=(dp(12), dp(8), dp(12), dp(14)), spacing=dp(8))

            linha = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(8))
            cartao = Cartao(cor=SUPERFICIE, raio=RAIO, orientation="horizontal",
                            padding=(dp(12), 0), size_hint_y=None, height=dp(50))
            self.entrada = TextInput(hint_text="Escreva ou toque em OUVIR...", multiline=False,
                                     font_name=FONTE, font_size=sp(15), background_color=(0, 0, 0, 0),
                                     foreground_color=TEXTO, cursor_color=VERDE,
                                     hint_text_color=TEXTO_FRACO, padding=(0, dp(14)))
            self.entrada.bind(on_text_validate=self.enviar_texto)
            cartao.add_widget(self.entrada)
            linha.add_widget(cartao)

            self.btn_ouvir = Toque(text="OUVIR", cor=VERDE_ESCURO, cor_texto=VERDE_CLARO,
                                   tamanho=11.5, negrito=True, size_hint_x=None, width=dp(78),
                                   acao=self.ouvir)
            linha.add_widget(self.btn_ouvir)

            self.btn_enviar = Toque(text=">", cor=VERDE, cor_texto=FUNDO, tamanho=20, negrito=True,
                                    size_hint_x=None, width=dp(50), acao=self.enviar_texto)
            self.btn_enviar.text = ""
            Clock.schedule_once(lambda dt: self.btn_enviar.desenhar_simbolo("seta"), 0)
            linha.add_widget(self.btn_enviar)
            area.add_widget(linha)

            return area

        # ---------------- gaveta lateral ----------------
        def abrir_gaveta(self):
            if self.gaveta:
                return
            self.gaveta = ModalView(size_hint=(None, 1), width=min(Window.width * 0.82, dp(310)),
                                    background_color=(0, 0, 0, 0.55), anchor_x="left",
                                    auto_dismiss=True)
            painel = Cartao(cor=FUNDO, borda=BORDA, raio=0, orientation="vertical",
                            padding=(dp(18), dp(22)), spacing=dp(4))
            self.gaveta.add_widget(painel)

            # marca
            titulo = Label(text="D E L T A", color=VERDE_CLARO, font_name=FONTE, font_size=sp(24),
                           bold=True, size_hint_y=None, height=dp(38), halign="left", valign="middle")
            titulo.bind(size=lambda *a: setattr(titulo, "text_size", titulo.size))
            painel.add_widget(titulo)
            self.lbl_gaveta = Label(text=self.cerebro.tratamento().upper(), color=TEXTO_FRACO,
                                    font_name=FONTE, font_size=sp(10.5), bold=True, size_hint_y=None,
                                    height=dp(22), halign="left", valign="middle")
            self.lbl_gaveta.bind(size=lambda *a: setattr(self.lbl_gaveta, "text_size", self.lbl_gaveta.size))
            painel.add_widget(self.lbl_gaveta)

            separador = Widget(size_hint_y=None, height=dp(18))
            with separador.canvas:
                self._sep_cor = Color(*BORDA)
                self._sep = Rectangle(pos=(dp(18), 0), size=(dp(1), dp(1)))
            separador.bind(pos=lambda *a: self._sep_repos(separador),
                           size=lambda *a: self._sep_repos(separador))
            painel.add_widget(separador)

            itens = [
                ("CONVERSA", "voltar para o chat", self.fechar_gaveta),
                ("LEMBRETES", "o que você marcou", self.ver_lembretes),
                ("MEMÓRIA", "o que eu sei de você", self.ver_memoria),
                ("AGENDA DE HOJE", "compromissos do dia", self.ver_hoje),
                ("ONDE ESTOU", "sua localização", self.onde_estou),
                ("BATERIA", "carga do celular", self.ver_bateria),
                ("LIGAR", "escolher um contato", self._escolher_contato),
                ("COMPARTILHAR", "abrir o compartilhamento", self._compartilhar_delta),
                ("LANTERNA", "acender / apagar", self._lanterna),
                ("AJUSTES", "chave, nome e voz", self.configuracoes),
                ("LIMPAR CONVERSA", "apagar o histórico", self._limpar_conversa),
                ("ESQUECER TUDO", "apagar a memória", self._esquecer_tudo),
            ]

            rolagem = ScrollView(do_scroll_x=False, bar_width=dp(2), bar_color=VERDE_ESCURO)
            dentro = BoxLayout(orientation="vertical", spacing=dp(2), size_hint_y=None)
            dentro.bind(minimum_height=dentro.setter("height"))
            for nome, descricao, acao in itens:
                dentro.add_widget(self._item_gaveta(nome, descricao, acao))
            rolagem.add_widget(dentro)
            painel.add_widget(rolagem)

            rodape = Label(text="Delta Mobile 1.0", color=TEXTO_FRACO, font_name=FONTE,
                           font_size=sp(10), size_hint_y=None, height=dp(24), halign="left")
            rodape.bind(size=lambda *a: setattr(rodape, "text_size", rodape.size))
            painel.add_widget(rodape)

            self.gaveta.open()

        def _sep_repos(self, w):
            self._sep.pos = (w.x + dp(18), w.y)
            self._sep.size = (w.width - dp(36), 1)

        def _item_gaveta(self, nome, descricao, acao):
            caixa = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(52),
                              padding=(dp(4), dp(6)), spacing=0)
            titulo = Label(text=nome, color=TEXTO, font_name=FONTE, font_size=sp(13.5), bold=True,
                           halign="left", valign="bottom", size_hint_y=None, height=dp(20))
            titulo.bind(size=lambda *a: setattr(titulo, "text_size", titulo.size))
            sub = Label(text=descricao, color=TEXTO_FRACO, font_name=FONTE, font_size=sp(10.5),
                        halign="left", valign="top", size_hint_y=None, height=dp(16))
            sub.bind(size=lambda *a: setattr(sub, "text_size", sub.size))
            caixa.add_widget(titulo)
            caixa.add_widget(sub)

            marcador = Widget(size_hint_x=None, width=dp(3))
            with marcador.canvas:
                self._mc = Color(*VERDE)
                self._mr = RoundedRectangle(radius=[dp(2)])
            marcador.bind(pos=lambda *a: (setattr(self._mr, "pos", marcador.pos),
                                          setattr(self._mr, "size", marcador.size)),
                          size=lambda *a: (setattr(self._mr, "pos", marcador.pos),
                                           setattr(self._mr, "size", marcador.size)))

            linha = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(10))
            linha.add_widget(marcador)
            linha.add_widget(caixa)

            botao = Toque(text="", cor=(0, 0, 0, 0), size_hint_y=None, height=dp(52))
            linha.add_widget(Widget(size_hint_x=None, width=0))

            def tocar(inst):
                self.fechar_gaveta()
                Clock.schedule_once(lambda dt: acao(), 0.22)

            linha.bind(on_touch_down=lambda inst, t: (tocar(inst) if inst.collide_point(*t.pos) else None))
            return linha

        def fechar_gaveta(self):
            if self.gaveta:
                self.gaveta.dismiss()
                self.gaveta = None

        # ---------------- conversa (ações) ----------------
        def _balao(self, texto, de_mim):
            linha = BoxLayout(size_hint_y=None, spacing=dp(6))
            linha.bind(minimum_height=linha.setter("height"))
            b = Balão(texto, de_mim=de_mim, size_hint_x=0.88)
            if de_mim:
                linha.add_widget(Label(size_hint_x=0.12))
                linha.add_widget(b)
            else:
                linha.add_widget(b)
                linha.add_widget(Label(size_hint_x=0.12))
            self.lista.add_widget(linha)
            return b

        def _estado(self, texto, cor=None):
            self.lbl_estado.text = texto
            self.lbl_estado.color = cor or VERDE
            if texto in ("ESCUTANDO", "PENSANDO"):
                self.pulso.ligar()
            else:
                self.pulso.desligar()

        def enviar_texto(self, *a):
            texto = self.entrada.text.strip()
            if not texto:
                return
            self.entrada.text = ""
            self._perguntar(texto)

        def _perguntar(self, texto):
            self._balao(texto, de_mim=True)
            self._estado("PENSANDO", VERDE)
            self.btn_ouvir.disabled = True

            def trabalhar():
                resp = self.cerebro.responder(texto)
                Clock.schedule_once(lambda dt: self._mostrar_resposta(resp), 0)

            threading.Thread(target=trabalhar, daemon=True).start()

        def _mostrar_resposta(self, resp):
            self._estado("PRONTO", TEXTO_FRACO)
            self.btn_ouvir.disabled = False
            self._balao(resp, de_mim=False)
            if self.cerebro.cfg.get("falar_respostas", True):
                threading.Thread(target=Celular.tocar, args=(resp,), daemon=True).start()
            Celular.vibrar(70)

        # ---------------- voz ----------------
        def ouvir(self, *a):
            self._estado("ESCUTANDO", VERDE)
            self.btn_ouvir.disabled = True
            threading.Thread(target=self._ouvir_thread, daemon=True).start()

        def _ouvir_thread(self):
            texto = ""
            if NO_ANDROID:
                Clock.schedule_once(lambda dt: self._ouvir_popup(), 0)
                return
            try:
                from plyer import stt          # type: ignore
                stt.start()
                time.sleep(6)
                stt.stop()
                texto = (stt.results or [""])[0]
            except Exception:
                texto = ""
            Clock.schedule_once(lambda dt: self._fim_da_escuta(texto), 0)

        def _fim_da_escuta(self, texto):
            self.btn_ouvir.disabled = False
            self._estado("PRONTO", TEXTO_FRACO)
            if texto:
                self._perguntar(texto)
            else:
                self._balao("Não entendi. Tente falar mais perto do microfone.", de_mim=False)

        def _ouvir_popup(self):
            caixa = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(14))
            caixa.add_widget(Label(text="No PC não há microfone: escreva o que você diria.",
                                   color=TEXTO_SUAVE, font_name=FONTE, font_size=sp(13),
                                   size_hint_y=None, height=dp(30)))
            campo = TextInput(hint_text="ex.: me lembra de ligar amanhã às 9", multiline=False,
                              size_hint_y=None, height=dp(48), font_name=FONTE, font_size=sp(15),
                              background_color=SUPERFICIE_2, foreground_color=TEXTO,
                              cursor_color=VERDE, padding=(dp(12), dp(14)))
            caixa.add_widget(campo)
            pop = Popup(title="", content=caixa, size_hint=(0.92, 0.42), title_color=VERDE,
                        separator_color=VERDE, background_color=FUNDO)

            def ok(*a):
                texto = campo.text.strip()
                pop.dismiss()
                self._fim_da_escuta(texto)

            caixa.add_widget(BotaoPrimario("Enviar", ok, size_hint_y=None, height=dp(46)))
            pop.open()

        # ---------------- telas da gaveta ----------------
        def _popup_lista(self, titulo, linhas, vazio, ao_tocar=None):
            """Lista rolável dentro de um popup — usada por lembretes e contatos."""
            caixa = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(12))
            pop = Popup(title="", content=caixa, size_hint=(0.94, 0.82), title_color=VERDE,
                        separator_color=VERDE, background_color=FUNDO)

            cab = Label(text=titulo, color=VERDE_CLARO, font_name=FONTE, font_size=sp(17), bold=True,
                        size_hint_y=None, height=dp(34), halign="left")
            cab.bind(size=lambda *a: setattr(cab, "text_size", cab.size))
            caixa.add_widget(cab)

            if not linhas:
                v = Label(text=vazio, color=TEXTO_SUAVE, font_name=FONTE, font_size=sp(13),
                          halign="left", valign="top")
                v.bind(size=lambda *a: setattr(v, "text_size", v.size))
                caixa.add_widget(v)
            else:
                rolagem = ScrollView(do_scroll_x=False, bar_width=dp(2), bar_color=VERDE_ESCURO)
                dentro = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
                dentro.bind(minimum_height=dentro.setter("height"))
                for principal, secundario, dado in linhas:
                    cartao = Cartao(cor=SUPERFICIE, orientation="vertical", size_hint_y=None,
                                    height=dp(62), padding=(dp(12), dp(8)), spacing=dp(2))
                    p = Label(text=principal, color=TEXTO, font_name=FONTE, font_size=sp(14),
                              bold=True, halign="left", valign="bottom", size_hint_y=None, height=dp(24))
                    p.bind(size=lambda *a: setattr(p, "text_size", p.size))
                    s = Label(text=secundario, color=TEXTO_FRACO, font_name=FONTE, font_size=sp(11),
                              halign="left", valign="top", size_hint_y=None, height=dp(20))
                    s.bind(size=lambda *a: setattr(s, "text_size", s.size))
                    cartao.add_widget(p)
                    cartao.add_widget(s)
                    if ao_tocar:
                        cartao.bind(on_touch_down=lambda inst, t, d=dado:
                                    (pop.dismiss(), ao_tocar(d)) if inst.collide_point(*t.pos) else None)
                    dentro.add_widget(cartao)
                rolagem.add_widget(dentro)
                caixa.add_widget(rolagem)

            caixa.add_widget(Toque(text="Fechar", cor=SUPERFICIE_2, acao=pop.dismiss,
                                   size_hint_y=None, height=dp(44)))
            pop.open()

        def ver_lembretes(self, *a):
            itens = self.cerebro.lembretes()
            dias = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
            linhas = []
            for item in itens:
                quando = item.get("quando", "")
                try:
                    d = datetime.strptime(quando, "%Y-%m-%d %H:%M")
                    rotulo = f"{dias[d.weekday()]} {d.strftime('%d/%m')} · {d.strftime('%H:%M')}"
                except Exception:
                    rotulo = quando
                linhas.append((item["texto"], rotulo + "  (toque para concluir)", item))

            def concluir(item):
                self.cerebro.concluir(item["id"])
                self._balao("Concluído: " + item["texto"], de_mim=False)

            self._popup_lista("LEMBRETES", linhas,
                              "Nenhum lembrete pendente.\n\nDiga: \"Delta, me lembra de tomar remédio "
                              "amanhã às 9\".", concluir)

        def ver_memoria(self, *a):
            fatos = self.cerebro.mem.get("fatos", [])
            linhas = [(f.split("||", 1)[-1], f.split("||", 1)[0] if "||" in f else "", None)
                      for f in reversed(fatos[-40:])]
            self._popup_lista("MEMÓRIA", linhas,
                              "Ainda não sei nada de você.\n\nDiga: \"Delta, lembra que eu prefiro café "
                              "sem açúcar\".")

        def ver_hoje(self, *a):
            itens = self.cerebro.agenda_do_dia()
            linhas = [(i["texto"], i.get("quando", "")[11:], i) for i in itens]
            self._popup_lista("AGENDA DE HOJE", linhas, "Nada marcado para hoje.")

        def onde_estou(self, *a):
            self._estado("LOCALIZANDO", VERDE)

            def pegar():
                pos = Celular.localizacao()
                if not pos:
                    msg = ("Não consegui pegar sua localização. Confira se a permissão está liberada "
                           "nos Ajustes do Android.") if not NO_ANDROID else \
                          "Localização só funciona no celular (no PC eu não tenho GPS)."
                else:
                    lat, lon = pos
                    msg = (f"Você está em {lat:.5f}, {lon:.5f}.\n\n"
                           f"https://www.google.com/maps?q={lat},{lon}")
                Clock.schedule_once(lambda dt: (self._estado("PRONTO", TEXTO_FRACO),
                                                self._balao(msg, de_mim=False)), 0)

            threading.Thread(target=pegar, daemon=True).start()

        def ver_bateria(self, *a):
            pct, carregando = Celular.bateria()
            estado = "carregando" if carregando else "na bateria"
            self._balao(f"Bateria em {pct}% ({estado}).", de_mim=False)

        def _escolher_contato(self):
            lista = Celular.contatos()
            if not lista:
                self._balao("Não consegui ler seus contatos. Confira a permissão nos Ajustes do Android.",
                            de_mim=False)
                return
            linhas = [(nome, fone, fone) for nome, fone in lista[:120]]
            self._popup_lista("LIGAR PARA", linhas, "Nenhum contato encontrado.",
                              lambda fone: self._balao(Celular.ligar(fone), de_mim=False))

        def _compartilhar_delta(self):
            Celular.compartilhar("Estou usando o Delta, meu assistente pessoal no celular.", "Delta")
            self._balao("Abrindo o compartilhamento.", de_mim=False)

        def _lanterna(self):
            self._balao(Celular.lanterna(True), de_mim=False)

        def _limpar_conversa(self):
            self.lista.clear_widgets()
            self.cerebro.hist = []
            _gravar_json(HIST_PATH, [])
            self._balao("Conversa limpa. Podemos começar de novo.", de_mim=False)

        def _esquecer_tudo(self):
            self.cerebro.mem["fatos"] = []
            self.cerebro.mem["perfil"] = {}
            _gravar_json(MEM_PATH, self.cerebro.mem)
            self._balao("Apaguei tudo o que eu sabia sobre você.", de_mim=False)

        def configuracoes(self, *a):
            caixa = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(14))
            pop = Popup(title="", content=caixa, size_hint=(0.94, 0.86), title_color=VERDE,
                        separator_color=VERDE, background_color=FUNDO)

            cab = Label(text="AJUSTES", color=VERDE_CLARO, font_name=FONTE, font_size=sp(17),
                        bold=True, size_hint_y=None, height=dp(30), halign="left")
            cab.bind(size=lambda *a: setattr(cab, "text_size", cab.size))
            caixa.add_widget(cab)

            def rotulo(t):
                l = Label(text=t, color=TEXTO_SUAVE, font_name=FONTE, font_size=sp(11.5), bold=True,
                          size_hint_y=None, height=dp(20), halign="left")
                l.bind(size=lambda *a: setattr(l, "text_size", l.size))
                caixa.add_widget(l)

            def campo(texto, senha=False):
                e = TextInput(text=texto, multiline=False, size_hint_y=None, height=dp(46),
                              font_name=FONTE, font_size=sp(14), background_color=SUPERFICIE_2,
                              foreground_color=TEXTO, cursor_color=VERDE, password=senha,
                              padding=(dp(12), dp(13)))
                caixa.add_widget(e)
                return e

            rotulo("CHAVE DA IA (GRÁTIS, NA GROQ)")
            campo_chave = campo(self.cerebro.chave(), senha=True)
            rotulo("SEU NOME")
            campo_nome = campo(self.cerebro.cfg.get("nome_usuario", ""))

            falar = self.cerebro.cfg.get("falar_respostas", True)
            btn_falar = Toque(text="FALAR AS RESPOSTAS: " + ("SIM" if falar else "NÃO"),
                              cor=SUPERFICIE_2, tamanho=12.5, negrito=True, size_hint_y=None,
                              height=dp(44))
            caixa.add_widget(btn_falar)

            def alternar(*a2):
                nao_local = not self.cerebro.cfg.get("falar_respostas", True)
                self.cerebro.salvar_cfg(falar_respostas=nao_local)
                btn_falar.text = "FALAR AS RESPOSTAS: " + ("SIM" if nao_local else "NÃO")

            btn_falar.bind(on_release=alternar)

            def salvar(*a2):
                self.cerebro.salvar_cfg(groq_api_key=campo_chave.text.strip(),
                                        nome_usuario=campo_nome.text.strip())
                pop.dismiss()
                self._balao("Ajustes salvos.", de_mim=False)
                if self.lbl_gaveta:
                    self.lbl_gaveta.text = self.cerebro.tratamento().upper()

            caixa.add_widget(BotaoPrimario("SALVAR", salvar, size_hint_y=None, height=dp(48)))
            caixa.add_widget(Toque(text="Pegar a chave grátis (abre o site)", cor=SUPERFICIE_2,
                                   tamanho=12.5, size_hint_y=None, height=dp(42),
                                   acao=lambda: Celular.abrir_url("https://console.groq.com/keys")))
            caixa.add_widget(Toque(text="Fechar", cor=SUPERFICIE_2, acao=pop.dismiss,
                                   size_hint_y=None, height=dp(42)))
            pop.open()

        # ---------------- relógio e avisos ----------------
        def _relogio(self, dt):
            self.lbl_hora.text = datetime.now().strftime("%H:%M")
            self._checar_agenda()

        def _checar_agenda(self):
            agora = datetime.now().strftime("%Y-%m-%d %H:%M")
            for item in self.cerebro.agenda:
                if item.get("feito") or item.get("avisado"):
                    continue
                if item.get("quando", "") <= agora:
                    item["avisado"] = True
                    _gravar_json(AGENDA_PATH, self.cerebro.agenda)
                    Celular.notificar("Delta", item["texto"])
                    Celular.vibrar(400)
                    self._balao("LEMBRETE · " + item["texto"], de_mim=False)

        def _avisar_pendencias(self):
            itens = self.cerebro.lembretes()
            if itens:
                self._balao(f"Você tem {len(itens)} lembrete(s) pendente(s). Toque no menu (canto "
                            f"superior esquerdo) e abra LEMBRETES.", de_mim=False)

        def on_stop(self):
            self.cerebro.salvar_cfg()

    return DeltaApp


def main():
    App = construir_interface()
    App().run()


if __name__ == "__main__":
    main()
