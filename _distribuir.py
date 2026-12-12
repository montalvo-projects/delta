# -*- coding: utf-8 -*-
"""
_distribuir.py - monta o pacote do Delta para entregar a outras pessoas.

O que faz:
  1. Gera dist\\Delta.exe (onefile, sem console, com icone).
  2. Cria a pasta "pacote_delta" com o exe + os arquivos que ele usa.
  3. Limpa os dados pessoais: chave da API, contatos, historico, memoria, treino,
     contratos gerados e logs. A configuracao padrao vai SEM chave.
  4. Gera "Delta.zip" pronto para mandar por WhatsApp / Drive.

Uso:  .venv\\Scripts\\python.exe _distribuir.py
"""

import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
PY = BASE / ".venv" / "Scripts" / "python.exe"
PY = PY if PY.exists() else Path(sys.executable)

SAIDA = BASE / "pacote_delta"
ZIP = BASE / "Delta.zip"

# arquivos do usuario que NAO podem ir no pacote
PESSOAIS = ["contatos.json", "historico.json", "memory.json", "lembretes.json",
            "treino.json", "modelos_contrato.json", "acoes.log", "delta.log",
            "jarvis.log", "config.json", "notas.txt"]

LEIAME = r"""DELTA - assistente pessoal
===========================

COMO USAR
1. Coloque o Delta.exe numa pasta só dele, por exemplo:
   C:\Users\SEU_USUARIO\Delta
   (nao abra direto de dentro do ZIP)
2. Clique duas vezes em Delta.exe.
   Na primeira vez ele demora ~40 segundos. Depois e rapido.
3. Na primeira vez o Delta abre uma janela explicando tudo e pede a sua
   chave gratuita da Groq (o passo a passo esta na propria tela).
   E so colar e clicar em Testar.

PRECISA DE INTERNET
   A voz e a inteligencia do Delta funcionam pela internet.

ATALHOS
  Ctrl+Alt+D  falar um comando sem dizer "Delta"
  Ctrl+Alt+S  parar a fala

DICAS
  - Fale "Delta" e depois o comando: "Delta, abre o Chrome", "Delta, me lembra
    de pagar a conta amanha as 9".
  - Configuracoes: coloque seu nome, como quer ser chamado e a personalidade.
  - Nao mova o Delta.exe sozinho: ele grava suas configuracoes, contatos e
    historico na mesma pasta onde esta.
  - Para desinstalar, apague a pasta Delta.
"""


def passo(msg):
    print("\n=== " + msg + " ===", flush=True)


def main():
    exe = BASE / "dist" / "Delta.exe"
    if "--sem-build" not in sys.argv:          # o build pode ser feito antes, em outro processo
        passo("1/4 Gerando o executavel (dist\\Delta.exe)")
        r = subprocess.run([str(PY), "-m", "PyInstaller", "--noconfirm", "Delta.spec"], cwd=BASE)
        if r.returncode != 0 or not exe.exists():
            print("ERRO: o PyInstaller falhou (feche o Delta se estiver aberto).")
            return 1
    if not exe.exists():
        print("ERRO: dist\\Delta.exe nao existe (rode sem --sem-build).")
        return 1
    print("  ok: %.0f MB" % (exe.stat().st_size / 1e6))

    passo("2/4 Montando a pasta do pacote")
    if SAIDA.exists():
        shutil.rmtree(SAIDA, ignore_errors=True)
    SAIDA.mkdir()
    shutil.copy2(exe, SAIDA / "Delta.exe")
    shutil.copy2(BASE / "delta.ico", SAIDA / "delta.ico")

    cfg_src = BASE / "config_distribuicao.json"
    if not cfg_src.exists():
        print("ERRO: config_distribuicao.json nao existe.")
        return 1
    cfg = json.loads(cfg_src.read_text(encoding="utf-8"))
    cfg["groq_api_key"] = ""
    cfg["chaves_ia"] = {}
    cfg["discord_webhooks"] = {}
    (SAIDA / "config.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    print("  config.json padrao gravado (sem chave de API)")

    (SAIDA / "LEIA-ME.txt").write_text(LEIAME, encoding="utf-8", newline="")
    print("  LEIA-ME.txt gravado")

    # versao e a "carteira de identidade" do Delta (o que ele é, o que tem)
    try:
        sys.path.insert(0, str(BASE))
        import delta_core as _c
        (SAIDA / "VERSION").write_text((BASE / "VERSION").read_text(encoding="utf-8").strip(), encoding="utf-8")
        cfg_tmp = json.loads((SAIDA / "config.json").read_text(encoding="utf-8"))
        identidade = (
            f"Sou o Delta versão {(BASE / 'VERSION').read_text(encoding='utf-8').strip()}, assistente pessoal no "
            f"computador do usuário (Windows). Fui feito para agir: conversar, controlar o computador por "
            f"ferramentas, cuidar de arquivos, mensagens, lembretes, rotinas agendadas, contratos e treino. "
            f"Minha personalidade é '{cfg_tmp.get('persona_preset')}', chamando o usuário de "
            f"'{cfg_tmp.get('tratamento')}'. Minhas IAs são gratuitas (Groq e outras) e eu passo de uma para a "
            f"outra quando uma atinge o limite.")
        (SAIDA / "identidade.json").write_text(json.dumps({"perfil": {"sobre_mim": identidade}}, ensure_ascii=False,
                                                         indent=2), encoding="utf-8")
        print("  VERSION e identidade.json gravados")
    except Exception as e:
        print("  AVISO: não consegui gravar VERSION/identidade:", e)

    passo("3/4 Conferindo que nada pessoal sobrou")
    sobrou = False
    for p in SAIDA.rglob("*"):
        if p.is_file() and p.suffix.lower() in (".json", ".txt"):
            texto = p.read_text(encoding="utf-8", errors="ignore")
            if "gsk_" in texto.replace("gsk_)", "").replace("gsk_.", ""):
                print("  ATENCAO: chave encontrada em", p.name)
                sobrou = True
    print("  ok" if not sobrou else "  CORRIJA antes de distribuir")
    if sobrou:
        return 1

    passo("4/4 Gerando o ZIP")
    if ZIP.exists():
        ZIP.unlink()
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        # o .exe entra SEM compressao (ja e comprimido): zipar de novo deixa a
        # abertura lenta e aumenta a chance de o antivirus travar o arquivo
        for p in sorted(SAIDA.rglob("*")):
            if p.is_file():
                comp = zipfile.ZIP_STORED if p.suffix.lower() == ".exe" else zipfile.ZIP_DEFLATED
                z.write(p, Path("Delta") / p.relative_to(SAIDA), compress_type=comp)
    print("  ok: %.0f MB" % (ZIP.stat().st_size / 1e6))
    print("\nPronto. Entregue o arquivo:", ZIP)
    return 0


if __name__ == "__main__":
    sys.exit(main())
