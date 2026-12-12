"""
TREINO DO DELTA - sistema de missões e evolução (estilo "Solo Leveling").

O Delta vira seu treinador: monta missões do dia a partir do que você quer treinar,
cobra a conclusão, dá XP, sobe de nível (E -> S) e mostra a sequência de dias.
Tudo fica salvo em treino.json, na mesma pasta do Delta.

Não depende de IA: as missões saem de uma biblioteca pronta por área. O Delta pode
criar missões personalizadas também (a IA chama criar_missao com o texto).
"""
from __future__ import annotations

import json
import random
from datetime import datetime, timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent
ARQUIVO = BASE / "treino.json"

# ---------------------------------------------------------------- níveis
# XP acumulado necessário para cada nível. Estilo "ranks" de Solo Leveling.
NIVEIS = [
    ("E", 0), ("E+", 150), ("D", 400), ("D+", 800), ("C", 1500),
    ("C+", 2500), ("B", 4000), ("B+", 6000), ("A", 9000), ("A+", 13000),
    ("S", 18000), ("S+", 25000), ("Monarca", 40000),
]

# ---------------------------------------------------------------- biblioteca de missões
# area -> lista de (dificuldade, titulo, descricao)
MISSOES = {
    "estudo": [
        (1, "Bloco de foco", "25 minutos de estudo sem celular, em um assunto só."),
        (2, "Revisão ativa", "Explique em voz alta, sem consultar, o que estudou ontem."),
        (2, "Flashcards", "Revise 20 cartões (ou anote 10 perguntas do conteúdo)."),
        (3, "Resumo de 1 página", "Feche o material e escreva 1 página do que aprendeu."),
        (3, "Resolver 5 questões", "Faça 5 exercícios e corrija um por um, anotando o erro."),
    ],
    "leitura": [
        (1, "10 páginas", "Leia 10 páginas de um livro, sem interrupção."),
        (2, "20 páginas", "Leia 20 páginas e escreva uma frase de resumo por capítulo."),
        (2, "Anotar 3 ideias", "Marque 3 ideias que você quer aplicar do que leu."),
    ],
    "corpo": [
        (1, "Alongamento", "10 minutos de alongamento ao acordar."),
        (2, "Caminhada 30 min", "Caminhe 30 minutos em ritmo constante."),
        (3, "Treino completo", "Treino de força de 40 minutos (ou a sua rotina)."),
        (2, "Água", "Beba 2 litros de água no dia."),
        (2, "Dormir cedo", "Deite até o horário que você definiu, sem tela 30 min antes."),
    ],
    "mente": [
        (1, "Meditação 5 min", "5 minutos de respiração, sentado, olhos fechados."),
        (1, "Gratidão", "Escreva 3 coisas boas do dia, por específicas que sejam."),
        (2, "Diário", "Escreva 10 linhas sobre o dia: o que funcionou e o que não."),
        (2, "Sem rede social 1h", "Uma hora inteira sem rede social, de propósito."),
    ],
    "trabalho": [
        (2, "Prioridade única", "Escolha a tarefa mais importante e faça ela primeiro, antes de tudo."),
        (3, "Bloco profundo", "90 minutos na tarefa mais difícil, sem notificações."),
        (2, "Fechar pendências", "Resolva 3 pendências pequenas que estão te pesando."),
        (2, "Planejar amanhã", "Antes de parar, escreva as 3 tarefas de amanhã."),
    ],
    "habilidade": [
        (2, "Prática deliberada", "30 minutos praticando o ponto exato em que você erra."),
        (3, "Entregar algo pequeno", "Termine e mostre uma versão pequena do que está aprendendo."),
        (2, "Estudar 1 referência", "Analise como um profissional da área resolve o mesmo problema."),
    ],
    "disciplina": [
        (1, "Acordar no horário", "Levante no horário combinado, sem soneca."),
        (2, "Zero desculpa", "Faça a missão que você mais adiou nesta semana."),
        (1, "Arrumar a base", "Arrume a mesa/ambiente antes de começar a trabalhar."),
    ],
}

ALIASES = {
    "estudos": "estudo", "estudar": "estudo", "prova": "estudo", "concurso": "estudo", "faculdade": "estudo",
    "ler": "leitura", "livro": "leitura",
    "exercicio": "corpo", "academia": "corpo", "treino": "corpo", "saude": "corpo", "fisico": "corpo",
    "meditacao": "mente", "mental": "mente", "emocional": "mente", "calma": "mente",
    "servico": "trabalho", "produtividade": "trabalho", "carreira": "trabalho",
    "programacao": "habilidade", "codigo": "habilidade", "idioma": "habilidade", "ingles": "habilidade",
    "musica": "habilidade", "desenho": "habilidade",
    "rotina": "disciplina", "habito": "disciplina", "constancia": "disciplina",
}

PESO_XP = {1: 10, 2: 20, 3: 35}


# ---------------------------------------------------------------- persistência
def _vazio():
    return {"xp": 0, "nivel": "E", "sequencia": 0, "melhor_sequencia": 0, "ultimo_dia": "",
            "areas": [], "meta_diaria": 3, "missoes": [], "historico": [], "total_feitas": 0}


def carregar():
    try:
        d = json.loads(ARQUIVO.read_text(encoding="utf-8"))
        base = _vazio()
        base.update(d if isinstance(d, dict) else {})
        return base
    except Exception:
        return _vazio()


def salvar(d):
    ARQUIVO.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def _hoje():
    return datetime.now().strftime("%Y-%m-%d")


def nivel_de(xp):
    atual = NIVEIS[0]
    for nome, minimo in NIVEIS:
        if xp >= minimo:
            atual = (nome, minimo)
    prox = None
    for nome, minimo in NIVEIS:
        if minimo > xp:
            prox = (nome, minimo)
            break
    return atual, prox


def _norm(t):
    t = (t or "").lower()
    trocas = {"á": "a", "â": "a", "ã": "a", "à": "a", "é": "e", "ê": "e", "í": "i", "ó": "o",
              "ô": "o", "õ": "o", "ú": "u", "ç": "c"}
    for a, b in trocas.items():
        t = t.replace(a, b)
    return t


def _area(area):
    a = _norm(area).strip()
    if a in MISSOES:
        return a
    for palavra, chave in ALIASES.items():
        if palavra in a:
            return chave
    return None


def _proximo_id(d):
    return max([m.get("id", 0) for m in d["missoes"]] + [0]) + 1


# ---------------------------------------------------------------- comandos
def configurar(areas, meta_diaria=None):
    d = carregar()
    escolhidas = []
    for a in (areas or []):
        k = _area(a)
        if k and k not in escolhidas:
            escolhidas.append(k)
    if not escolhidas:
        return ("Não reconheci a área. Escolha entre: " + ", ".join(sorted(MISSOES)) +
                " (ou fale 'estudo', 'corpo', 'mente', 'trabalho', 'leitura', 'habilidade', 'disciplina').")
    d["areas"] = escolhidas
    if meta_diaria:
        d["meta_diaria"] = max(1, min(8, int(meta_diaria)))
    salvar(d)
    return (f"Anotado. Vou treinar você em: {', '.join(escolhidas)}. "
            f"Meta: {d['meta_diaria']} missão(ões) por dia. Peça 'missões de hoje' quando quiser começar.")


def gerar_missoes(quantidade=None, areas=None):
    """Monta as missões do dia (sem repetir as pendentes)."""
    d = carregar()
    areas = [a for a in (_area(x) for x in (areas or d.get("areas") or list(MISSOES)[:3])) if a]
    if not areas:
        areas = ["estudo", "corpo", "mente"]
    qtd = quantidade or d.get("meta_diaria", 3)
    pendentes_titulos = {m["titulo"] for m in d["missoes"] if not m.get("feita")}
    pool = [(a, t) for a in areas for t in MISSOES.get(a, []) if t[1] not in pendentes_titulos]
    if not pool:
        pool = [(a, t) for a in areas for t in MISSOES.get(a, [])]
    random.shuffle(pool)
    # garante variedade: uma de cada área primeiro
    escolhidas, usadas = [], set()
    for a in areas:
        for item in pool:
            if item[0] == a and a not in usadas:
                escolhidas.append(item)
                usadas.add(a)
                break
    for item in pool:
        if len(escolhidas) >= qtd:
            break
        if item not in escolhidas:
            escolhidas.append(item)
    novas = []
    for area, (dif, titulo, desc) in escolhidas[:qtd]:
        m = {"id": _proximo_id(d), "area": area, "titulo": titulo, "descricao": desc,
             "dificuldade": dif, "xp": PESO_XP.get(dif, 10), "feita": False, "criada": _hoje(),
             "concluida": ""}
        d["missoes"].append(m)
        novas.append(m)
    salvar(d)
    return novas


def criar_missao(titulo, descricao="", area="habilidade", dificuldade=2, xp=None):
    d = carregar()
    dif = max(1, min(3, int(dificuldade or 2)))
    m = {"id": _proximo_id(d), "area": _area(area) or "habilidade", "titulo": (titulo or "Missão").strip(),
         "descricao": (descricao or "").strip(), "dificuldade": dif,
         "xp": int(xp) if xp else PESO_XP.get(dif, 20), "feita": False, "criada": _hoje(), "concluida": ""}
    d["missoes"].append(m)
    salvar(d)
    return m


def concluir(alvo=""):
    """Marca como feita a missão (por id ou por pedaço do título). Sem alvo, a primeira pendente."""
    d = carregar()
    pend = [m for m in d["missoes"] if not m.get("feita")]
    if not pend:
        return "Não há missão pendente. Peça 'missões de hoje' que eu monto o treino.", None
    escolhida = None
    alvo = (alvo or "").strip()
    if alvo.isdigit():
        escolhida = next((m for m in pend if m["id"] == int(alvo)), None)
    if not escolhida and alvo:
        n = _norm(alvo)
        escolhida = next((m for m in pend if n in _norm(m["titulo"]) or _norm(m["titulo"]) in n), None)
    if not escolhida:
        escolhida = pend[0]

    escolhida["feita"] = True
    escolhida["concluida"] = _hoje()
    d["total_feitas"] = d.get("total_feitas", 0) + 1
    antes_nivel, _ = nivel_de(d["xp"])
    d["xp"] = d.get("xp", 0) + escolhida["xp"]

    hoje = _hoje()
    if d.get("ultimo_dia") != hoje:
        ontem = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        d["sequencia"] = (d.get("sequencia", 0) + 1) if d.get("ultimo_dia") == ontem else 1
        d["ultimo_dia"] = hoje
        d["melhor_sequencia"] = max(d.get("melhor_sequencia", 0), d["sequencia"])
    d["historico"].append({"dia": hoje, "titulo": escolhida["titulo"], "xp": escolhida["xp"]})
    d["historico"] = d["historico"][-200:]
    depois_nivel, _ = nivel_de(d["xp"])
    salvar(d)

    partes = [f"Missão cumprida: {escolhida['titulo']} (+{escolhida['xp']} XP)."]
    if depois_nivel[0] != antes_nivel[0]:
        partes.append(f"SUBIU DE NÍVEL: {antes_nivel[0]} -> {depois_nivel[0]}!")
    restantes = [m for m in d["missoes"] if not m.get("feita")]
    partes.append(f"Faltam {len(restantes)} hoje." if restantes else "Todas as missões do dia estão feitas. Bom trabalho.")
    partes.append(progresso_texto(d))
    return " ".join(partes), escolhida


def progresso_texto(d=None):
    d = d or carregar()
    (nome, minimo), prox = nivel_de(d.get("xp", 0))
    if prox:
        falta = prox[1] - d["xp"]
        barra = f"{d['xp']}/{prox[1]} XP (faltam {falta} para {prox[0]})"
    else:
        barra = f"{d['xp']} XP (nível máximo)"
    pend = len([m for m in d["missoes"] if not m.get("feita")])
    return (f"Nível {nome} | {barra} | sequência: {d.get('sequencia', 0)} dia(s) "
            f"(recorde {d.get('melhor_sequencia', 0)}) | {pend} missão(ões) pendente(s) | "
            f"{d.get('total_feitas', 0)} concluídas no total.")


def missoes_do_dia():
    d = carregar()
    pend = [m for m in d["missoes"] if not m.get("feita")]
    if not pend:
        pend = gerar_missoes()
        if not pend:
            return "Não consegui montar missões. Diga quais áreas quer treinar (estudo, corpo, mente, trabalho...)."
        d = carregar()
    linhas = ["MISSÕES DE HOJE"]
    for m in pend:
        estrelas = "★" * m["dificuldade"]
        linhas.append(f"[{m['id']}] {m['titulo']} {estrelas} (+{m['xp']} XP)")
        if m.get("descricao"):
            linhas.append(f"     {m['descricao']}")
    linhas.append("")
    linhas.append(progresso_texto(d))
    linhas.append("Quando terminar, diga 'cumpri <número>' ou 'cumpri <nome da missão>'.")
    return "\n".join(linhas)


def pular(id_ou_titulo):
    d = carregar()
    alvo = (id_ou_titulo or "").strip()
    for m in d["missoes"]:
        if m.get("feita"):
            continue
        if (alvo.isdigit() and m["id"] == int(alvo)) or (alvo and _norm(alvo) in _norm(m["titulo"])):
            m["feita"] = True
            m["concluida"] = "pulada"
            salvar(d)
            return f"Missão pulada: {m['titulo']}. Sem XP desta vez."
    return "Não achei essa missão entre as pendentes."


def historico(dias=7):
    d = carregar()
    if not d["historico"]:
        return "Ainda não há histórico. Comece com 'missões de hoje'."
    corte = (datetime.now() - timedelta(days=dias)).strftime("%Y-%m-%d")
    itens = [h for h in d["historico"] if h["dia"] >= corte]
    if not itens:
        return f"Nada concluído nos últimos {dias} dias. Bora recomeçar?"
    por_dia = {}
    for h in itens:
        por_dia.setdefault(h["dia"], []).append(h)
    linhas = [f"ÚLTIMOS {dias} DIAS"]
    for dia in sorted(por_dia, reverse=True):
        total = sum(x["xp"] for x in por_dia[dia])
        linhas.append(f"{dia}: {len(por_dia[dia])} missão(ões), {total} XP")
    linhas.append("")
    linhas.append(progresso_texto(d))
    return "\n".join(linhas)


def resetar():
    d = carregar()
    areas, meta = d.get("areas", []), d.get("meta_diaria", 3)
    novo = _vazio()
    novo["areas"], novo["meta_diaria"] = areas, meta
    salvar(novo)
    return "Treino zerado. Áreas e meta mantidas."


def ajuda():
    return ("Treino estilo Solo Leveling: eu monto missões do dia, você cumpre, ganha XP e sobe de nível "
            "(E, E+, D, D+, C, C+, B, B+, A, A+, S, S+, Monarca), com sequência de dias.\n"
            "Comandos: 'treino de estudo e corpo' (define as áreas) | 'missões de hoje' | "
            "'cumpri 1' ou 'cumpri <nome>' | 'pulei 2' | 'meu progresso' | 'histórico' | "
            "'cria uma missão: ...' | 'zerar treino'.")


# ---------------------------------------------------------------- ferramentas do Delta
def t_configurar_treino(areas, meta_diaria=None):
    return configurar(areas, meta_diaria)


def t_gerar_missoes(quantidade=None, areas=None):
    novas = gerar_missoes(quantidade, areas)
    if not novas:
        return "Não consegui montar missões agora."
    return missoes_do_dia()


def t_criar_missao(titulo, descricao="", area="habilidade", dificuldade=2, xp=None):
    m = criar_missao(titulo, descricao, area, dificuldade, xp)
    return f"Missão criada: [{m['id']}] {m['titulo']} (+{m['xp']} XP)."


def t_concluir_missao(missao=""):
    texto, _ = concluir(missao)
    return texto


def t_pular_missao(missao=""):
    return pular(missao)


def t_progresso_treino():
    return progresso_texto()


def t_historico_treino(dias=7):
    return historico(dias)


def t_zerar_treino():
    return resetar()


if __name__ == "__main__":
    print(ajuda())
    print(configurar(["estudo", "corpo"]))
    print(missoes_do_dia())
