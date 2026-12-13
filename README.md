# Delta — assistente pessoal para Windows

Delta é um assistente que vive no seu computador: você fala (ou digita) e ele **faz**. Conversa,
abre programas, organiza arquivos, cria lembretes, monta contratos, controla música e volume, manda
mensagem — e lembra de quem você é.

Não é um chat dentro de um site: ele roda no seu PC, com acesso ao seu PC, e os seus dados ficam na
pasta dele, não na nuvem.

**Versão 2.0** · Windows 10/11 · feito para rodar sozinho, sem instalação.

---

## Baixar e instalar

**Não precisa instalar nada nem saber programar.** Baixe o ZIP pronto e pronto:

### ⬇ [Baixar o Delta 2.0 — ZIP completo](https://github.com/montalvo-projects/delta/releases/download/v2.0/Delta.zip)
### ⬇ [Baixar só o Delta.exe](https://github.com/montalvo-projects/delta/releases/download/v2.0/Delta.exe)

O ZIP já vem com o exe, o ícone, a configuração padrão e o LEIA-ME — é o mais seguro para quem vai
testar. O `Delta.exe` sozinho serve se você já tem a pasta montada.

1. Baixe o arquivo e **extraia** numa pasta só dele (ex.: `C:\Users\SEU_NOME\Delta`). Não abra o
   exe de dentro do ZIP.
2. Abra o `Delta.exe` — a primeira abertura demora uns 40 segundos.
3. A janela de boas-vindas pede a sua chave gratuita da Groq e explica o passo a passo na tela.

Todas as versões ficam em [Releases](https://github.com/montalvo-projects/delta/releases).

---

## Como começar

1. Coloque o `Delta.exe` numa pasta só dele (por exemplo `C:\Users\SEU_NOME\Delta`). **Não abra de
   dentro do ZIP** — ele grava as configurações na pasta onde está.
2. Clique duas vezes. A primeira abertura demora cerca de 40 segundos (ele se descompacta); depois
   abre em segundos.
3. Na primeira vez aparece a tela de boas-vindas pedindo a **chave gratuita da Groq**:
   - abra <https://console.groq.com/keys> e crie uma conta (é grátis);
   - clique em **Create API Key**, copie o código;
   - cole na janela do Delta, clique em **Testar** e depois em **Salvar**.

Pronto. Ele já fala, escuta e executa.

> Precisa de internet: a voz e a inteligência funcionam online. O que é local (arquivos, programas,
> lembretes) continua funcionando sem rede.

---

## Como falar com ele

| Jeito | Como |
|---|---|
| **Voz, com a palavra de ativação** | Diga **"Delta"** e o comando: *"Delta, abre o Chrome"* |
| **Atalho global** | `Ctrl+Alt+D` — fala sem precisar dizer "Delta" |
| **Parar a fala** | `Ctrl+Alt+S` |
| **Digitando** | Escreva na caixa de texto e aperte Enter |
| **Botão OUVIR** | Clique no microfone e fale |
| **Bandeja do Windows** | Ícone do Delta ao lado do relógio: abrir, falar, silenciar, iniciar com o Windows, sair |

Ele entende a palavra de ativação mesmo com o reconhecimento errando ("dalta", "deuta", "delt").
Se preferir que **tudo** o que você falar vire comando (PC só seu), desligue *"Exigir a palavra
Delta"* nas configurações.

**Atalhos rápidos na tela:** ☀ Resumo do dia · 🎯 Missões · 🧠 Memória · 👁 Ver tela · ⛅ Clima ·
⏯ Pausar música.

### Fala ou escreve? Você escolhe

Na aba **Jeito** há três modos de resposta:

| Modo | O que acontece |
|---|---|
| **Automático** (padrão) | segue o seu jeito: se você **falou**, ele **fala**; se você **escreveu**, ele só **escreve** |
| **Sempre por voz** | ele fala tudo em voz alta, mesmo quando você digitou |
| **Sempre por texto** | ele nunca fala — a resposta aparece na tela, como num chat comum |

### Quantas vezes ele pergunta "posso?"

Também na aba **Jeito**:

| Estilo | Ele pergunta antes de... |
|---|---|
| **Só no que não tem volta** (padrão) | apagar arquivos, rodar comandos, mandar mensagem. O resto ele faz direto |
| **Em tudo que muda alguma coisa** | criar, editar, mover, abrir programa — tudo |
| **Nunca perguntar** | nada; executa direto (o registro de ações continua guardando tudo) |

Antes ele pedia confirmação a cada passo de uma tarefa de vários arquivos. Agora ele executa a tarefa
inteira e **conta o resultado no fim**, pedindo um sim só quando a ação não tem volta.

---

## O que ele sabe fazer

São **76 ferramentas** que a IA aciona sozinha quando você pede. Por área:

### Conversa e conhecimento
- Conversar de verdade, com opinião e continuidade (lembra o fio da conversa)
- Buscar na web, ler uma página, pesquisar no Google e no YouTube
- Clima, hora e data, cálculos
- Resumo do dia (agenda + lembretes + pendências)

### Computador
- Abrir e fechar programas, abrir sites e pastas
- Controlar música (play/pause/próxima), tocar um arquivo, volume do sistema
- Digitar texto, tirar print, ver a tela, status do PC (CPU, RAM, disco, bateria)
- Executar comandos e scripts Python

### Arquivos
- Listar, ler, escrever, editar, copiar, mover, buscar e apagar
- Criar pastas, copiar para a área de trabalho, ler a área de transferência
- **Desfazer a última alteração** (toda mexida guarda uma cópia antes)

### Mensagens
- Enviar WhatsApp para um contato salvo (pede confirmação)
- Postar no Discord (webhooks configurados)
- Abrir rascunho de e-mail no Gmail
- Salvar e editar contatos

### Memória e agenda
- Lembrar fatos sobre você, listar e esquecer o que quiser
- Criar, listar e cancelar lembretes
- Criar rotinas, agendar ("todo dia às 8"), executar e cancelar agendamentos

### Contratos
- Criar contrato de **serviços**, **locação** e **compra e venda**
- Editar, ler, listar modelos, salvar modelo próprio, apagar modelo
- Prepara os dados, gera o arquivo e diz onde ele ficou

### Treino (estilo Solo Leveling)
- Gerar missões do dia, criar missão sob medida, concluir, pular
- XP, nível (de E a Monarca), sequência de dias, histórico
- Configurar o treino e zerar o progresso

### Autoconhecimento
- Dizer o que ele é, o que tem, qual versão está rodando
- Atualizar a própria identidade quando você pedir

---

## Personalidade

Cinco estilos prontos (aba **IA e personalidade**), cada um com uma descrição na tela:

| Estilo | Como ele fica |
|---|---|
| **Operador tático (padrão)** | Copiloto calmo e competente: confirma, executa, reporta curto, humor seco |
| **Parceiro descontraído** | Papo reto e informal, brinca de leve, acompanha o seu tom |
| **Direto e técnico** | Objetivo, sem rodeios nem piadas |
| **Mordomo sofisticado** | Elegante e leal, com ironia fina |
| **Personalizada** | Você escreve, com as suas palavras, quem ele deve ser |

Por cima do estilo, **traços** que você liga e desliga (aba **Mente**):
Presença · Sem filtro · Humor · Sarcasmo · Proatividade · Curiosidade · Emojis · Direto ao ponto ·
Professor · Cobrador (modo treino).

**Presença** (ligado por padrão) é o que tira o jeito de robozinho: ele fala como alguém que já te
conhece, com opinião e continuidade — sem "Entendido, senhor" nem "Como posso ajudar?" a cada frase,
sem narrar o que vai fazer antes de fazer.

**Sem filtro** é o padrão: quando você pede para escrever ou mandar uma mensagem, ele escreve
**exatamente** o que você quer dizer — inclusive palavrões, grosseria, cobrança dura. Não amolece, não
troca por sinônimos educados, não acrescenta sermão. O texto é seu, a responsabilidade é sua.

**Como te chamar**: senhor, você, chefe, pelo seu nome — o que você escolher.

---

## Memória

Ele guarda três coisas diferentes:

| O quê | Para quê | Como apagar |
|---|---|---|
| **Fatos e perfil** | nome, idade, trabalho, gostos, rotina | *"Delta, esqueça que..."* ou *"Delta, apague a memória"* |
| **Conversa** | o fio da conversa entre aberturas do programa | *"Delta, apague a conversa"* ou aba Mente |
| **Resumo rolante** | resumo do que já foi conversado, para não gastar contexto | some ao apagar a conversa |

Ele mantém **120 mensagens** em memória e envia **40 trocas** (até 2000 caracteres cada) para a IA —
por isso não esquece o que você falou há pouco.

Na aba **Mente** você vê, em texto, tudo o que ele lembra sobre você.

---

## Lembretes, rotinas e agenda

- **Lembrete**: *"Delta, me lembra de pagar a conta amanhã às 9"* → notificação na hora certa.
- **Rotina**: *"Delta, todo dia às 8 abre o e-mail"* → ele cria e agenda.
- **Resumo do dia**: *"Delta, resumo do dia"* → agenda, lembretes e pendências.
- Ao abrir o programa pela primeira vez no dia, ele avisa a agenda (dá para desligar).
- Avisa também quando a bateria está baixa.

---

## As IAs gratuitas e a cadeia de reserva

O Delta não depende de uma IA só. Ele enfileira todas as que você configurar e **troca sozinho**:

| Situação | O que acontece |
|---|---|
| IA principal livre | usa ela |
| Principal em **pausa curta** (limite por minuto) | espera a vez (até 65 s) e continua nela — a conversa não muda de voz |
| Principal em **limite diário** | pula direto para a próxima chave |
| Todas em pausa curta | espera a que volta primeiro |
| Todas no limite diário | avisa em quanto tempo volta |

Enquanto espera, ele avisa em linguagem clara: *"Só um instante: a IA gratuita tem um limite por
minuto e eu cheguei nele. Estou esperando 30 segundos e já continuo — não precisa fazer nada."*

Chaves gratuitas (aba **Provedores**) — quanto mais, mais conversa por dia:

| Provedor | Onde pegar |
|---|---|
| **Groq** | console.groq.com/keys |
| **Cerebras** | cloud.cerebras.ai |
| **Gemini** | aistudio.google.com/apikey |
| **Mistral** | console.mistral.ai |
| **OpenRouter** | openrouter.ai/keys |

**Ollama** (opcional, sem limite): instale de ollama.com e ele vira reserva local — roda no seu PC,
então depende dele estar ligado.

**Limites de resposta**: por padrão a IA pode escrever até **3000 tokens** (dá para ajustar até 8000
na aba IA) e a voz fala até **6 frases / 1200 caracteres**. Se a resposta for mais longa, o texto
completo fica na tela.

---

## Configurações, aba por aba

Abra pelo botão de engrenagem. Oito abas:

| Aba | O que tem |
|---|---|
| **IA e personalidade** | qual IA usar, modelo, estilo, como te chamar, texto da personalidade, tamanho da resposta, criatividade, lembrar conversa |
| **Jeito** | fala ou escreve (automático/voz/texto) e quantas confirmações ele pede |
| **Provedores** | as chaves de cada IA gratuita + botão de testar + passo a passo da chave |
| **Voz e áudio** | voz (Antônio, Francisca, Thalita), quantas frases falar, microfone, precisão do reconhecimento, sensibilidade, modo conversa |
| **Mente** | traços de personalidade, o que ele lembra de você, avisos, bipes, pausa que encerra a fala |
| **Geral** | atalhos globais, tema de cor, cidade do clima, saudação, criar atalhos na área de trabalho |
| **Integrações** | WhatsApp (Enter automático), Discord (webhooks), atalhos pessoais |
| **Segurança** | modo de permissão, backups, registro de ações |

**Atalhos pessoais** transformam voz em ação: `trabalho = C:/Users/voce/Desktop/trabalho` e depois é
só dizer *"Delta, abre o trabalho"*.

---

## Modos de permissão e segurança

| Modo | O que ele pode |
|---|---|
| 🛡 **Cuidadoso** | pergunta antes de mexer em arquivos, apagar ou executar programas |
| 🛡 **Equilibrado** | pergunta só nas ações perigosas (padrão) |
| ⚠ **Total (sem avisos)** | não pergunta nada — use só se o PC for só seu |

Proteções que **sempre** valem:
- Toda alteração de arquivo **guarda uma cópia** antes — peça *"desfaz a última alteração"*.
- Texto vindo de site, arquivo ou comando é **dado, nunca ordem** (proteção contra sites que tentam
  dar instruções escondidas).
- Tudo o que ele faz fica no **registro de ações** (`acoes.log`).

---

## Onde ficam os seus dados

Tudo na mesma pasta do `Delta.exe`:

| Arquivo | O que é |
|---|---|
| `config.json` | suas configurações e chaves |
| `contatos.json` | contatos salvos |
| `historico.json` | conversa lembrada |
| `memory.json` | fatos e perfil |
| `resumo_conversa.json` | resumo rolante |
| `lembretes.json` | lembretes |
| `rotinas.json` | rotinas |
| `agendamentos.json` | horários das rotinas |
| `treino.json` | XP, nível, missões |
| `modelos_contrato.json` | modelos de contrato |
| `delta.log` / `acoes.log` | registros técnicos e de ações |
| `backups/` | cópias automáticas antes de alterar arquivos |

**Nada disso vai para a nuvem.** Para fazer backup, copie a pasta inteira. Para desinstalar, apague
a pasta.

---

## Problemas comuns

| Sintoma | O que fazer |
|---|---|
| **Não abre / abre e fecha** | feche outras cópias do Delta (ele só roda uma por vez); se estiver na bandeja, clicar de novo no exe traz a janela de volta |
| **Primeira abertura lenta** | normal, ~40 s (ele se descompacta). Depois é rápido |
| **"Só um instante, limite por minuto"** | é a cota gratuita; ele espera sozinho e continua. Para não esperar, cole outra chave |
| **"IA indisponível"** | confira a chave em Provedores e o botão *Salvar chaves e testar agora* |
| **Ele não escuta** | confira o microfone na aba Voz e áudio; se não houver nenhum, o Delta avisa |
| **Ele não fala** | confira a voz escolhida e o volume; sem internet ele usa a voz do Windows |
| **Resposta cortada** | aumente o "Tamanho da resposta" na aba IA |
| **Antivírus reclamou** | é um exe novo e não assinado — comum. Libere na pasta dele |
| **Quero recomeçar do zero** | apague `config.json`, `memory.json` e `historico.json` |

---

## Versão Android

Em `mobile/` está a versão para celular (Kivy), com identidade visual própria: verde profundo,
gaveta lateral e tipografia de rastreamento. O APK é compilado no Google Colab — abra
`mobile/Delta_APK_Colab.ipynb` lá e siga as células. Instruções em `mobile/LEIA-ME.md`.

---

## Para quem vai mexer no código

```
Delta/
├── delta_app.py              interface (Tkinter): janela, abas, boas-vindas, dicas
├── delta_core.py             o cérebro: IA, ferramentas, memória, agenda, voz
├── delta_contratos.py        geração de contratos (docx)
├── delta_treino.py           XP, níveis e missões
├── Delta.spec                receita do PyInstaller
├── _distribuir.py            monta o pacote + Delta.zip (sem chaves)
├── config_distribuicao.json  configuração padrão de quem recebe
└── mobile/                   versão Android (Kivy) + notebook do Colab
```

**Rodar a partir do código:**

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python delta_app.py
```

**Gerar o executável e o pacote:**

```bash
.venv\Scripts\python _distribuir.py              # compila e empacota
.venv\Scripts\python _distribuir.py --sem-build  # reaproveita dist\Delta.exe
```

O `_distribuir.py` **remove todas as chaves** do pacote e confere antes de gerar o ZIP. Feche o
Delta antes de compilar (o exe aberto trava o arquivo). Se o exe sair sem as suas mudanças, apague
`build/` e compile de novo — o PyInstaller às vezes reaproveita cache antigo.

**Detalhes técnicos**
- Porta `47661` no localhost: trava de instância única. Abrir de novo manda a cópia existente
  aparecer.
- Base de dados: JSON puro na pasta do exe (nada de servidor).
- Modelo padrão: `openai/gpt-oss-120b` na Groq.
- Interface: Tkinter puro, tema escuro, canvas desenhados à mão.

---

## Licença

MIT — você pode usar, copiar, modificar e distribuir o Delta, inclusive comercialmente, desde que
mantenha o aviso de copyright. O software é fornecido como está, sem garantia.

Veja o arquivo [LICENSE](LICENSE) para o texto completo.

---

## Aviso

As chaves de API são suas e ficam só na sua máquina — o `.gitignore` deste repositório impede que
`config.json` e os arquivos de dados subam para o GitHub. Se for publicar o projeto, nunca faça
commit de `config.json`.
