# DELTA MOBILE — versão Android

Este é o Delta para celular: mesma inteligência e memória, interface feita para
tela de dedo, com as funções que só o celular tem.

## Testar no celular agora (5 passos)

1. Baixe o arquivo `delta_mobile.zip` e o `Delta_APK_Colab.ipynb`.
2. Abra <https://colab.research.google.com> → **Upload** → escolha o `.ipynb`.
3. Rode a célula **1** (instala as ferramentas). Leva ~3 minutos.
4. Rode a célula **2**, escolha o `delta_mobile.zip` quando ela pedir o arquivo.
5. Rode a célula **3** (compila). A primeira vez leva de **20 a 40 minutos** — é normal.
   No fim ela baixa o **`delta-1.0-arm64-v8a_armeabi-v7a-debug.apk`**.

Mande esse APK para o celular (WhatsApp para si mesmo, cabo USB ou Google Drive) e toque
nele para instalar. O Android vai avisar que é de "fonte desconhecida" — é esperado, é só
permitir para o app que abriu o arquivo.

Na primeira abertura o Delta pede a sua **chave da Groq** (a mesma do PC, grátis em
<https://console.groq.com/keys>). Cole, toque em **Testar** e depois em **Salvar**.

> O APK é **debug** (assinado com chave de teste) — serve para testar, não para publicar
> na Play Store.

## Identidade visual

O app tem uma cara própria, diferente do Delta do PC: verde profundo quase preto,
tipografia com espaçamento largo na marca (**D E L T A**), cartões de canto
arredondado com borda fina, um selo de estado que muda (**PRONTO / ESCUTANDO /
PENSANDO / LOCALIZANDO**) e um halo verde que pulsa enquanto ele escuta ou pensa.

**Menu lateral** (três traços no canto superior esquerdo): é por ele que se chega a
tudo o que não é conversa.

| Item | O que faz |
|---|---|
| CONVERSA | volta para o chat |
| LEMBRETES | lista os lembretes; toque em um para concluir |
| MEMÓRIA | o que o Delta sabe de você |
| AGENDA DE HOJE | compromissos do dia |
| ONDE ESTOU | sua localização, com link do mapa |
| BATERIA | carga do celular |
| LIGAR | escolhe um contato e abre o telefone |
| COMPARTILHAR | abre o compartilhamento do Android |
| LANTERNA | acende / apaga |
| AJUSTES | chave da IA, seu nome e a voz |
| LIMPAR CONVERSA | apaga o histórico |
| ESQUECER TUDO | apaga a memória |

## O que já funciona

- Conversa por texto e por voz (fala a resposta em voz alta).
- Memória: ele lembra o que você ensina e você pode pedir para esquecer.
- **Lembretes com data entendida**: "me lembra de tomar o remédio amanhã às 9",
  "beber água em 30 minutos", "ligar para a mãe hoje às 20h" — ele entende a hora
  e avisa com notificação e vibração. Tocar no lembrete marca como concluído.
- **Ligar**: "Delta, liga para o João" — procura nos contatos e abre o telefone.
- **Compartilhar**: "Delta, compartilha que estou testando o Delta" — abre a folha
  de compartilhamento do Android.
- **Agenda do dia**: "Delta, o que eu tenho hoje?"
- Tudo isso fica no **menu lateral** (três traços no canto superior esquerdo),
  para a tela principal ficar limpa, só com a conversa.
- Configurações dentro do app: chave da IA (grátis, na Groq), seu nome, e ligar
  ou desligar a voz.
- No PC ele também roda, para testar sem celular (microfone, GPS e contatos viram
  simulação).

## Como testar no PC (agora)

```
cd D:/Delta/mobile
../.venv/Scripts/python.exe delta_mobile.py
```

Na primeira vez, toque em **Ajustes**, cole sua chave da Groq
(`console.groq.com/keys`) e salve.

## Como gerar o APK (instalável no Android)

O APK é gerado no Linux (Buildozer). O Windows não consegue gerar sozinho, então
o caminho é um destes:

1. **WSL (Ubuntu) no seu próprio PC** — mais rápido para iterar.
   No PowerShell como administrador:
   ```
   wsl --install -d Ubuntu
   ```
   Depois, dentro do Ubuntu:
   ```
   sudo apt update
   sudo apt install -y git zip unzip openjdk-17-jdk python3-pip python3-venv \
        autoconf libtool pkg-config zlib1g-dev libncurses-dev libtinfo6 \
        cmake libffi-dev libssl-dev
   pip3 install --user buildozer cython
   cd /mnt/d/Delta/mobile
   ~/.local/bin/buildozer -v android debug
   ```
   O APK aparece em `mobile/bin/`.

2. **Google Colab** — não precisa instalar nada no PC. Sobe a pasta
   `mobile/` no Colab, roda os mesmos comandos e baixa o `.apk`.

3. **GitHub Actions** — automático a cada mudança (bom quando virar produto).

O primeiro build baixa cerca de 2 GB (SDK do Android) e leva de 30 a 60 minutos.
Os seguintes levam poucos minutos.

## O que ainda não tem (próximas versões)

- Mandar mensagem no WhatsApp (abrir a conversa é possível; enviar exige o app
  e permissões extras).
- Agenda do Google sincronizada.
- Câmera: tirar foto e o Delta descrever (precisa de um modelo com visão).
- Sincronizar memória e lembretes com o Delta do PC.
- Alarme com tela cheia (hoje o aviso é notificação + vibração + mensagem).

## Arquivos

- `delta_mobile.py` — o app inteiro (interface + cérebro).
- `buildozer.spec` — configuração do build do APK.
- `icone.png` — ícone do app.
- `Roboto-Regular.ttf` — fonte com acentos.
- `dados/` — criado ao rodar: `config.json`, `historico.json`, `memory.json`,
  `agenda.json`.
