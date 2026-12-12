# -*- coding: utf-8 -*-
"""
delta_contratos.py  -  módulo de CONTRATOS do DELTA

O que ele faz:
  * Lê contratos existentes (Word .docx, PDF com texto, .txt/.md/.rtf) e transforma
    em texto com MARCADORES nos trechos variáveis:
        {{nome_completo}}, {{cpf}}, {{valor_aluguel}} ...
  * Mantém uma BIBLIOTECA de modelos (modelos_contrato.json) por tipo de contrato:
    compra e venda, locação, prestação de serviços, comodato, doação, permuta,
    contrato de trabalho, confissão de dívida, NDA, contrato social...
  * Detecta o tipo do contrato sozinho (pelo texto e pelo nome do arquivo).
  * Preenche um modelo com os dados de uma pessoa e gera um NOVO contrato em
    .docx (formatado), .txt, .md ou .rtf - sempre sem tocar no original.
  * Troca APENAS os campos pedidos num contrato existente e salva uma cópia
    (nunca altera o arquivo original do usuário).

Sem dependência obrigatória: se python-docx e pypdf estiverem instalados, lê .docx
e PDF de verdade; sem eles, cai no Word/Windows (COM) e avisa.
"""

import io
import re
import json
import time
import unicodedata
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
BIBLIOTECA = BASE / "modelos_contrato.json"
GERADOS = BASE / "contratos_gerados"

# Pasta onde o Delta guarda os documentos dele (criada na primeira vez que precisar).
DOCUMENTOS = Path.home() / "Documents" / "Delta" / "Contratos"


def pasta_documentos(sub=""):
    """Cria (se preciso) e devolve a pasta de documentos do Delta."""
    d = DOCUMENTOS / sub if sub else DOCUMENTOS
    d.mkdir(parents=True, exist_ok=True)
    return d

# ============================================================
# TIPOS DE CONTRATO
# ============================================================

TIPOS = {
    "compra_venda": {
        "nome": "Compra e venda",
        "apelidos": ["compra e venda", "compra e venda de imovel", "compra e venda de veiculo",
                     "venda de imovel", "venda de veiculo", "compra de imovel", "compra de veiculo"],
        "partes": ["vendedor", "comprador"],
        "campos": [
            "nome_vendedor", "nacionalidade_vendedor", "estado_civil_vendedor", "profissao_vendedor",
            "rg_vendedor", "cpf_vendedor", "endereco_vendedor",
            "nome_comprador", "nacionalidade_comprador", "estado_civil_comprador", "profissao_comprador",
            "rg_comprador", "cpf_comprador", "endereco_comprador",
            "objeto", "descricao_objeto", "valor_total", "forma_pagamento", "prazo_entrega",
            "foro", "data_assinatura",
        ],
    },
    "locacao": {
        "nome": "Locação (aluguel)",
        "apelidos": ["locacao", "aluguel", "locacao de imovel", "arrendamento", "contrato de locacao",
                     "locacao residencial", "locacao comercial"],
        "partes": ["locador", "locatario"],
        "campos": [
            "nome_locador", "nacionalidade_locador", "estado_civil_locador", "profissao_locador",
            "rg_locador", "cpf_locador", "endereco_locador",
            "nome_locatario", "nacionalidade_locatario", "estado_civil_locatario", "profissao_locatario",
            "rg_locatario", "cpf_locatario", "endereco_locatario",
            "imovel", "endereco_imovel", "valor_aluguel", "dia_vencimento", "prazo_locacao",
            "valor_caucao", "indice_reajuste", "valor_multa", "foro", "data_assinatura",
        ],
    },
    "prestacao_servicos": {
        "nome": "Prestação de serviços",
        "apelidos": ["prestacao de servicos", "servicos", "contrato de servico", "consultoria",
                     "prestacao de servico"],
        "partes": ["contratante", "contratado"],
        "campos": [
            "nome_contratante", "nacionalidade_contratante", "estado_civil_contratante",
            "profissao_contratante", "rg_contratante", "cpf_contratante", "endereco_contratante",
            "nome_contratado", "nacionalidade_contratado", "estado_civil_contratado",
            "profissao_contratado", "rg_contratado", "cpf_contratado", "endereco_contratado",
            "objeto", "descricao_servico", "valor_total", "forma_pagamento", "prazo_execucao",
            "foro", "data_assinatura",
        ],
    },
    "comodato": {
        "nome": "Comodato (empréstimo gratuito)",
        "apelidos": ["comodato", "emprestimo de uso", "emprestimo gratuito"],
        "partes": ["comodante", "comodatario"],
        "campos": [
            "nome_comodante", "nacionalidade_comodante", "estado_civil_comodante", "profissao_comodante",
            "rg_comodante", "cpf_comodante", "endereco_comodante",
            "nome_comodatario", "nacionalidade_comodatario", "estado_civil_comodatario",
            "profissao_comodatario", "rg_comodatario", "cpf_comodatario", "endereco_comodatario",
            "objeto", "descricao_objeto", "prazo_comodato", "foro", "data_assinatura",
        ],
    },
    "doacao": {
        "nome": "Doação",
        "apelidos": ["doacao", "doacao de bem", "doacao de imovel"],
        "partes": ["doador", "donatario"],
        "campos": [
            "nome_doador", "nacionalidade_doador", "estado_civil_doador", "profissao_doador",
            "rg_doador", "cpf_doador", "endereco_doador",
            "nome_donatario", "nacionalidade_donatario", "estado_civil_donatario", "profissao_donatario",
            "rg_donatario", "cpf_donatario", "endereco_donatario",
            "objeto", "descricao_objeto", "valor_estimado", "foro", "data_assinatura",
        ],
    },
    "permuta": {
        "nome": "Permuta (troca)",
        "apelidos": ["permuta", "troca de bens", "escambo"],
        "partes": ["permutante_1", "permutante_2"],
        "campos": [
            "nome_permutante_1", "nacionalidade_permutante_1", "estado_civil_permutante_1",
            "profissao_permutante_1", "rg_permutante_1", "cpf_permutante_1", "endereco_permutante_1",
            "nome_permutante_2", "nacionalidade_permutante_2", "estado_civil_permutante_2",
            "profissao_permutante_2", "rg_permutante_2", "cpf_permutante_2", "endereco_permutante_2",
            "objeto_1", "descricao_objeto_1", "objeto_2", "descricao_objeto_2",
            "valor_torna", "foro", "data_assinatura",
        ],
    },
    "trabalho": {
        "nome": "Contrato de trabalho",
        "apelidos": ["trabalho", "contrato de trabalho", "emprego", "clt", "contratacao"],
        "partes": ["empregador", "empregado"],
        "campos": [
            "razao_social_empregador", "cnpj_empregador", "endereco_empregador",
            "nome_empregado", "nacionalidade_empregado", "estado_civil_empregado", "profissao_empregado",
            "rg_empregado", "cpf_empregado", "endereco_empregado",
            "cargo", "descricao_funcoes", "salario", "jornada", "data_inicio", "local_trabalho",
            "foro", "data_assinatura",
        ],
    },
    "confissao_divida": {
        "nome": "Confissão de dívida",
        "apelidos": ["confissao de divida", "divida", "nota promissoria", "emprestimo de dinheiro"],
        "partes": ["credor", "devedor"],
        "campos": [
            "nome_credor", "nacionalidade_credor", "estado_civil_credor", "profissao_credor",
            "rg_credor", "cpf_credor", "endereco_credor",
            "nome_devedor", "nacionalidade_devedor", "estado_civil_devedor", "profissao_devedor",
            "rg_devedor", "cpf_devedor", "endereco_devedor",
            "valor_divida", "forma_pagamento", "data_vencimento", "valor_multa", "foro", "data_assinatura",
        ],
    },
    "nda": {
        "nome": "Confidencialidade (NDA)",
        "apelidos": ["nda", "confidencialidade", "sigilo", "acordo de confidencialidade"],
        "partes": ["parte_reveladora", "parte_receptora"],
        "campos": [
            "nome_parte_reveladora", "cpf_parte_reveladora", "endereco_parte_reveladora",
            "nome_parte_receptora", "cpf_parte_receptora", "endereco_parte_receptora",
            "objeto", "prazo_sigilo", "valor_multa", "foro", "data_assinatura",
        ],
    },
    "cessao_direitos": {
        "nome": "Cessão de direitos",
        "apelidos": ["cessao de direitos", "cessao", "transferencia de direitos"],
        "partes": ["cedente", "cessionario"],
        "campos": [
            "nome_cedente", "nacionalidade_cedente", "estado_civil_cedente", "profissao_cedente",
            "rg_cedente", "cpf_cedente", "endereco_cedente",
            "nome_cessionario", "nacionalidade_cessionario", "estado_civil_cessionario",
            "profissao_cessionario", "rg_cessionario", "cpf_cessionario", "endereco_cessionario",
            "objeto", "descricao_objeto", "valor_total", "forma_pagamento", "foro", "data_assinatura",
        ],
    },
    "parceria": {
        "nome": "Parceria / acordo de cooperação",
        "apelidos": ["parceria", "acordo de parceria", "cooperacao", "contrato de parceria"],
        "partes": ["parte_1", "parte_2"],
        "campos": [
            "nome_parte_1", "cpf_parte_1", "endereco_parte_1",
            "nome_parte_2", "cpf_parte_2", "endereco_parte_2",
            "objeto", "descricao_objeto", "valor_total", "forma_pagamento", "prazo_execucao",
            "foro", "data_assinatura",
        ],
    },
    "contrato_social": {
        "nome": "Contrato social",
        "apelidos": ["contrato social", "constituicao de empresa", "ltda", "sociedade"],
        "partes": ["socio_1", "socio_2"],
        "campos": [
            "razao_social", "cnpj", "nome_fantasia", "endereco_sede", "objeto_social", "capital_social",
            "nome_socio_1", "cpf_socio_1", "endereco_socio_1",
            "nome_socio_2", "cpf_socio_2", "endereco_socio_2",
            "administrador", "prazo_sociedade", "foro", "data_assinatura",
        ],
    },
}

# palavras que revelam o tipo quando o modelo ainda não tem tipo marcado
_PISTAS = {
    "locacao": ["locacao", "locador", "locatario", "aluguel", "caucao", "imovel locado", "reajuste"],
    "compra_venda": ["compra e venda", "vendedor", "comprador", "adquirente", "alienante", "preco certo"],
    "prestacao_servicos": ["prestacao de servicos", "contratante", "contratado", "servicos", "honorarios"],
    "comodato": ["comodato", "comodante", "comodatario", "emprestimo gratuito"],
    "doacao": ["doacao", "doador", "donatario", "doacao pura"],
    "permuta": ["permuta", "permutante", "troca de bens"],
    "trabalho": ["empregador", "empregado", "salario", "jornada", "carteira de trabalho", "clt"],
    "confissao_divida": ["confissao de divida", "devedor", "credor", "nota promissoria"],
    "nda": ["confidencialidade", "nda", "sigilo", "informacoes confidenciais"],
    "contrato_social": ["contrato social", "socio", "capital social", "razao social", "ltda"],
    "cessao_direitos": ["cessao", "cedente", "cessionario", "transferencia de direitos"],
    "parceria": ["parceria", "cooperacao", "partes cooperam", "acordo de cooperacao"],
}

# rótulos bonitos para os campos
ROTULOS = {
    "nome": "Nome completo", "nacionalidade": "Nacionalidade", "estado_civil": "Estado civil",
    "profissao": "Profissão", "rg": "RG", "cpf": "CPF", "cnpj": "CNPJ", "endereco": "Endereço",
    "objeto": "Objeto", "descricao_objeto": "Descrição do objeto", "valor_total": "Valor total",
    "forma_pagamento": "Forma de pagamento", "prazo_entrega": "Prazo de entrega",
    "prazo_execucao": "Prazo de execução", "prazo_locacao": "Prazo da locação",
    "prazo_comodato": "Prazo do comodato", "prazo_sigilo": "Prazo do sigilo",
    "prazo_sociedade": "Prazo da sociedade", "imovel": "Imóvel", "endereco_imovel": "Endereço do imóvel",
    "valor_aluguel": "Valor do aluguel", "dia_vencimento": "Dia de vencimento",
    "valor_caucao": "Valor da caução", "indice_reajuste": "Índice de reajuste",
    "valor_multa": "Valor da multa", "valor_estimado": "Valor estimado",
    "valor_divida": "Valor da dívida", "valor_torna": "Valor da torna",
    "data_vencimento": "Data de vencimento", "data_assinatura": "Data de assinatura",
    "data_inicio": "Data de início", "foro": "Foro", "cargo": "Cargo",
    "descricao_funcoes": "Descrição das funções", "salario": "Salário", "jornada": "Jornada",
    "local_trabalho": "Local de trabalho", "razao_social": "Razão social",
    "nome_fantasia": "Nome fantasia", "endereco_sede": "Endereço da sede",
    "objeto_social": "Objeto social", "capital_social": "Capital social",
    "administrador": "Administrador", "razao_social_empregador": "Razão social do empregador",
    "cnpj_empregador": "CNPJ do empregador", "endereco_empregador": "Endereço do empregador",
}

# campos que sempre ganham valor automático quando o usuário não informa
AUTOMATICOS = {
    "data_assinatura": lambda: datetime.now().strftime("%d/%m/%Y"),
    "foro": lambda: "São Paulo/SP",
    "nacionalidade": lambda: "brasileiro(a)",
    "indice_reajuste": lambda: "IGP-M/FGV",
}


# ============================================================
# TEXTO E NORMALIZAÇÃO
# ============================================================

def sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFKD", str(t or "")) if not unicodedata.combining(c))


def norm(t):
    return re.sub(r"\s+", " ", sem_acento(t).lower()).strip()


def _txt(v):
    """Valor de campo como texto limpo (datas, números e listas também)."""
    if v is None:
        return ""
    if isinstance(v, bool):
        return "sim" if v else "não"
    if isinstance(v, (int, float)):
        if isinstance(v, float) and v == int(v):
            return str(int(v))
        return str(v).replace(".", ",") if isinstance(v, float) else str(v)
    if isinstance(v, (list, tuple)):
        return ", ".join(_txt(x) for x in v)
    return str(v).strip()


def rotulo(campo):
    if campo in ROTULOS:
        return ROTULOS[campo]
    if campo in ("__", "") or set(campo) <= {"_"}:
        return "linha de assinatura"
    # valor_1 -> "Valor 1", nome_locador -> "Nome do locador"
    m = re.match(r"^(.+?)_(\d+)$", campo)
    if m:
        return f"{rotulo(m.group(1))} {m.group(2)}"
    m = re.match(r"^(nome|cpf|rg|cnpj|endereco|nacionalidade|estado_civil|profissao|email|telefone)_(.+)$", campo)
    if m:
        base = ROTULOS.get(m.group(1), m.group(1).replace("_", " "))
        return f"{base} ({m.group(2).replace('_', ' ')})"
    return campo.replace("_", " ").capitalize()


# ============================================================
# LEITURA DE ARQUIVOS (docx, pdf, txt, rtf)
# ============================================================

EXTENSOES = (".docx", ".doc", ".pdf", ".txt", ".md", ".rtf")


def _ler_docx(caminho):
    try:
        import docx  # python-docx
    except ImportError:
        return None
    d = docx.Document(str(caminho))
    linhas = []
    for p in d.paragraphs:
        if p.text.strip():
            linhas.append(p.text)
    for tb in d.tables:
        for row in tb.rows:
            celulas = [c.text.strip() for c in row.cells if c.text.strip()]
            if celulas:
                linhas.append(" | ".join(celulas))
    return "\n".join(linhas)


def _ler_pdf(caminho):
    texto = None
    try:
        from pypdf import PdfReader
        texto = "\n".join((p.extract_text() or "") for p in PdfReader(str(caminho)).pages)
    except ImportError:
        try:
            from PyPDF2 import PdfReader
            texto = "\n".join((p.extract_text() or "") for p in PdfReader(str(caminho)).pages)
        except ImportError:
            texto = None
    except Exception:
        texto = None
    if texto is None:
        try:
            import fitz  # PyMuPDF
            with fitz.open(str(caminho)) as doc:
                texto = "\n".join(pg.get_text() for pg in doc)
        except Exception:
            texto = None
    return texto


def _ler_word_com(caminho):
    """Sem python-docx: pede ao Word (via COM) para abrir e salvar como texto."""
    try:
        import win32com.client as win32
    except ImportError:
        return None
    try:
        word = win32.DispatchEx("Word.Application")
        word.Visible = False
        doc = word.Documents.Open(str(Path(caminho).resolve()))
        tmp = str(Path(caminho).with_suffix(".delta_tmp.txt"))
        doc.SaveAs2(tmp, FileFormat=7)          # 7 = texto com formatação simples
        doc.Close(False)
        word.Quit()
        t = Path(tmp).read_text(encoding="utf-8", errors="replace")
        Path(tmp).unlink(missing_ok=True)
        return t
    except Exception:
        return None


def _ler_rtf(caminho):
    bruto = Path(caminho).read_bytes().decode("cp1252", "replace")
    bruto = re.sub(r"\\'([0-9a-fA-F]{2})", lambda m: bytes([int(m.group(1), 16)]).decode("cp1252", "replace"), bruto)
    bruto = re.sub(r"\\par[d]?", "\n", bruto)
    bruto = re.sub(r"\\[a-zA-Z]+-?\d* ?", "", bruto)
    bruto = re.sub(r"[{}]", "", bruto)
    return bruto


def ler_contrato(caminho):
    """Devolve (texto, erro). texto vazio = não consegui ler."""
    p = Path(caminho)
    if not p.is_file():
        return "", f"não encontrei o arquivo {p}"
    ext = p.suffix.lower()
    try:
        if ext == ".docx":
            t = _ler_docx(p)
            if t is None:
                t = _ler_word_com(p)
                if t is None:
                    return "", ("não consegui abrir .docx (falta a biblioteca python-docx e o Word não respondeu); "
                                "instale com: pip install python-docx")
            return t, ""
        if ext in (".doc", ".rtf"):
            t = _ler_word_com(p) if ext == ".doc" else _ler_rtf(p)
            if t is None:
                return "", ("não consegui abrir .doc antigo; abra no Word, salve como .docx e tente de novo")
            return t, ""
        if ext == ".pdf":
            t = _ler_pdf(p)
            if t is None:
                return "", "não consegui ler o PDF (instale pypdf: pip install pypdf)"
            if len(t.strip()) < 40:
                return "", ("o PDF parece escaneado (imagem), sem texto selecionável; "
                            "precisaria de OCR ou de uma versão em .docx")
            return t, ""
        if ext in (".txt", ".md"):
            dados = p.read_bytes()
            for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
                try:
                    return dados.decode(enc), ""
                except UnicodeDecodeError:
                    continue
        return "", f"formato {ext or '(sem extensão)'} não suportado"
    except Exception as e:
        return "", f"erro ao ler {p.name}: {e}"


# ============================================================
# DETECÇÃO DE TIPO
# ============================================================

def detectar_tipo(texto="", nome_arquivo=""):
    """Retorna (tipo, confiança 0..1). Pelo nome do arquivo primeiro, depois pelo conteúdo."""
    alvo_nome = norm(Path(nome_arquivo).stem if nome_arquivo else "")
    for tipo, dados in TIPOS.items():
        for ap in dados["apelidos"]:
            if ap and ap in alvo_nome:
                return tipo, 1.0
    corpo = norm(texto)[:20000]
    if not corpo:
        return None, 0.0
    pontos = {}
    for tipo, pistas in _PISTAS.items():
        pontos[tipo] = sum(corpo.count(p) for p in pistas)
    if not pontos or max(pontos.values()) == 0:
        return None, 0.0
    melhor = max(pontos, key=pontos.get)
    total = sum(pontos.values()) or 1
    return melhor, min(1.0, pontos[melhor] / total)


# ============================================================
# MARCADORES {{campo}}
# ============================================================

RE_MARCADOR = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")
RE_SOBRA = re.compile(r"[\[\(]\s*([A-Za-zÀ-ÿ0-9_ /]{2,40}?)\s*[\]\)]")   # [NOME], (CPF), [VALOR]
RE_SOBRA_CAMPO = re.compile(r"_{3,}|\u2026{2,}")


def campos_do_modelo(texto):
    """Lista ordenada e sem repetição dos campos {{...}} de um texto."""
    vistos = []
    for m in RE_MARCADOR.finditer(texto or ""):
        c = m.group(1)
        if c not in vistos:
            vistos.append(c)
    return vistos


def marcar_automaticamente(texto, tipo=None):
    """
    Converte um contrato em modelo: troca os DADOS (nomes, CPF, RG, valores, datas...)
    por {{campos}}, sem estragar o texto em volta.
    """
    t = (texto or "").replace("\r\n", "\n")
    dados = TIPOS.get(tipo) if tipo else None
    papeis = list(dados["partes"]) if dados else []
    # ---------- 1) nomes de pessoas (antes de tudo, com o texto ainda intacto) ----------
    # o papel de cada nome vem de quem vem logo antes dele: "LOCADOR: NOME"
    nomes = _achar_nomes(t)
    trocas = {}
    for nome in nomes:
        if papeis:
            campo = _papel_pela_posicao(t, nome, papeis)
        else:
            campo = "nome"
        trocas[nome] = campo
    for nome in sorted(trocas, key=len, reverse=True):
        campo = trocas[nome]
        # o papel de cada nome vem da posição dele no texto (LOCADOR: ... LOCATÁRIO: ...)
        if campo == "nome" and papeis:
            campo = _papel_pela_posicao(t, nome, papeis)
            trocas[nome] = campo
        t = re.sub(r"(?<![A-Za-zÀ-ÿ])%s(?![A-Za-zÀ-ÿ])" % re.escape(nome), "{{%s}}" % campo, t)

    # ---------- 2) documentos, datas, valores, contatos ----------
    t = re.sub(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b", "{{cpf}}", t)
    t = re.sub(r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b", "{{cnpj}}", t)
    t = re.sub(r"(?i)\b(RG|C\.?I\.?|identidade)\s*(?:n[º°.]?|n[uú]mero)?\s*[:.]?\s*[\dXx.\-]{5,15}",
               lambda m: m.group(1) + " nº {{rg}}", t)
    t = re.sub(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b", "{{data}}", t)
    t = re.sub(r"R\$\s*[\d.]{1,15},\d{2}", "{{valor}}", t)
    t = re.sub(r"\b[\w.+-]+@[\w-]+\.[\w.]{2,}\b", "{{email}}", t)
    t = re.sub(r"(?i)\b(telefone|tel\.?|celular|whatsapp)\s*[:.]?\s*\(?\d{2}\)?\s*\d{4,5}-?\d{4}",
               lambda m: m.group(1) + " {{telefone}}", t)
    # ---------- 3) o que o usuário deixou entre colchetes ou como linhas ----------
    t = RE_SOBRA.sub(lambda m: "{{%s}}" % _campo_de_rotulo(m.group(1)), t)
    t = RE_SOBRA_CAMPO.sub("{{__}}", t)
    # ---------- 4) numera campos repetidos, ligando aos papéis do tipo ----------
    return _numerar_por_papel(t, papeis)


# palavras que nunca são nome de pessoa (evita trocar título de cláusula por {{nome}})
_RAZAO = {"CONTRATO", "CLÁUSULA", "CLAUSULA", "PARÁGRAFO", "PARAGRAFO", "LOCADOR", "LOCATÁRIO",
          "LOCATARIO", "VENDEDOR", "COMPRADOR", "CONTRATANTE", "CONTRATADO", "COMODANTE", "COMODATÁRIO",
          "DOADOR", "DONATÁRIO", "PERMUTANTE", "EMPREGADOR", "EMPREGADO", "DEVEDOR", "CREDOR",
          "TESTEMUNHA", "OBJETO", "PREÇO", "PRECO", "PRAZO", "FORO", "OBRIGAÇÕES", "OBRIGACOES",
          "DISPOSIÇÕES", "DISPOSICOES", "CONSIDERAÇÕES", "DADOS", "ANEXO", "APÊNDICE", "PARTE",
          "REVELADORA", "RECEPTORA", "SÓCIO", "SOCIO", "BRASIL", "SÃO", "SAO", "RIO", "ESTADO",
          "MUNICÍPIO", "MUNICIPIO", "COMARCA", "JUSTIÇA", "JUSTICA", "NOME", "CPF", "CNPJ", "RG", "RUA",
          "AVENIDA", "AV", "TRAVESSA", "ALAMEDA", "BAIRRO", "CIDADE", "APARTAMENTO", "CASA", "SALA",
          "CONFISSÃO", "CONFISSAO", "DÍVIDA", "DIVIDA", "ACORDO", "LOCAÇÃO", "LOCACAO", "COMPRA", "VENDA",
          "SERVIÇOS", "SERVICOS", "PRESTAÇÃO", "PRESTACAO", "DOAÇÃO", "DOACAO", "PERMUTA", "COMODATO",
          "TRABALHO", "SOCIAL", "CONFIDENCIALIDADE", "IMÓVEL", "IMOVEL", "PESSOA", "FÍSICA", "JURÍDICA",
          "QUARTA", "QUINTA", "SEXTA", "SÉTIMA", "SETIMA", "OITAVA", "NONA", "DÉCIMA", "DECIMA",
          "PRIMEIRA", "SEGUNDA", "TERCEIRA", "DAS", "DOS", "E", "DE", "DA", "DO", "EM"}
_PARECE_RAZAO = re.compile(r"^(?:%s)\b" % "|".join(sorted(_RAZAO, key=len, reverse=True)))
_RE_NOME = re.compile(
    r"\b(?:[A-ZÁÂÃÀÉÊÍÓÔÕÚÇ][a-záâãàéêíóôõúç']{1,}|[A-ZÁÂÃÀÉÊÍÓÔÕÚÇ]{2,})"
    r"(?:\s+(?:d[aeo]s?\s+|e\s+)?(?:[A-ZÁÂÃÀÉÊÍÓÔÕÚÇ][a-záâãàéêíóôõúç']{1,}|[A-ZÁÂÃÀÉÊÍÓÔÕÚÇ]{2,})){1,4}\b")


def _achar_nomes(texto):
    """Nomes de pessoas no texto: 2 a 5 palavras capitalizadas, sem palavras de contrato."""
    achados = []
    for m in _RE_NOME.finditer(texto):
        nome = re.sub(r"\s+", " ", m.group(0)).strip()
        primeira = norm(nome).split(" ")[0].upper()
        if primeira in _RAZAO or _PARECE_RAZAO.match(nome.upper()):
            continue
        # descarta pedaços que são endereço/cláusula e não nome (ex.: "Apto 12" não casa aqui)
        palavras = nome.split(" ")
        if len(palavras) < 2:
            continue
        if sum(1 for w in palavras if norm(w) in ("de", "da", "do", "das", "dos", "e")) > 1:
            continue
        achados.append(nome)
    # tira nomes contidos em nomes maiores (SILVA dentro de CARLOS EDUARDO SILVA)
    achados.sort(key=len, reverse=True)
    finais = []
    for n in achados:
        if any(n in maior and n != maior for maior in finais):
            continue
        if n not in finais:
            finais.append(n)
    return finais


_RE_PAPEL = None


def _papel_pela_posicao(texto, nome, papeis):
    """Procura o papel (LOCADOR, LOCATÁRIO...) que aparece antes do nome no texto."""
    global _RE_PAPEL
    pos = texto.find(nome)
    if pos < 0:
        return "nome_" + papeis[0]
    antes = texto[:pos]
    melhor, melhor_pos = None, -1
    for p in papeis:
        chave = norm(p).split("_")[0]
        for mm in re.finditer(r"\b%s\b" % re.escape(chave), norm(antes)):
            if mm.start() > melhor_pos:
                melhor, melhor_pos = p, mm.start()
    return "nome_" + (melhor or papeis[0])


def _campo_de_rotulo(bruto):
    n = norm(bruto)
    mapa = {"nome": "nome", "nome completo": "nome", "cpf": "cpf", "cnpj": "cnpj", "rg": "rg",
            "endereco": "endereco", "valor": "valor", "data": "data", "telefone": "telefone",
            "email": "email", "nacionalidade": "nacionalidade", "estado civil": "estado_civil",
            "profissao": "profissao", "objeto": "objeto", "prazo": "prazo", "foro": "foro",
            "testemunha": "testemunha", "imovel": "imovel", "aluguel": "valor_aluguel"}
    if n in mapa:
        return mapa[n]
    return re.sub(r"[^a-z0-9]+", "_", n).strip("_") or "campo"


def _numerar_por_papel(texto, papeis):
    """
    - campos de nome: primeiro que aparece é o 1º papel, segundo é o 2º...
      {{nome_locador}} ... {{nome_locador}} -> {{nome_locador}} e {{nome_locatario}}
    - documentos (rg/cpf/endereco...): o bloco de cada papel, na ordem em que aparecem
    - campos genéricos repetidos: {{valor}} -> {{valor_1}}, {{valor_2}}
    """
    campos_nome = ("nome",) + tuple("nome_" + p for p in papeis)
    contagem = {}
    nomes_vistos = {}

    def troca(m):
        campo = m.group(1)
        if campo in campos_nome:
            contagem[campo] = contagem.get(campo, 0) + 1
            nomes_vistos[campo] = nomes_vistos.get(campo, 0) + 1
            k = nomes_vistos[campo]
            if papeis:
                if campo == "nome" and k <= len(papeis):
                    return "{{nome_%s}}" % papeis[k - 1]
                if campo.startswith("nome_"):
                    return "{{%s}}" % campo          # cada papel mantém o seu nome
            return "{{nome_%d}}" % k
        contagem[campo] = contagem.get(campo, 0) + 1
        i = contagem[campo]
        if i == 1 and not _repete_depois(texto, m.start(), campo):
            return "{{%s}}" % campo
        if papeis and campo in ("rg", "cpf", "cnpj", "endereco", "nacionalidade", "estado_civil",
                                "profissao", "email", "telefone") and i <= len(papeis):
            return "{{%s_%s}}" % (campo, papeis[i - 1])
        return "{{%s_%d}}" % (campo, i)

    return RE_MARCADOR.sub(troca, texto)


def _repete_depois(texto, pos, campo):
    return texto.find("{{%s}}" % campo, pos + 2) != -1


# ============================================================
# BIBLIOTECA DE MODELOS
# ============================================================

def _ler_biblioteca():
    try:
        d = json.loads(BIBLIOTECA.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _gravar_biblioteca(d):
    BIBLIOTECA.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def salvar_modelo(nome, texto, tipo=None, origem=None):
    """Guarda (ou atualiza) um modelo na biblioteca. Devolve mensagem."""
    if not (texto or "").strip():
        return "O contrato está vazio: não dá para salvar como modelo."
    if not tipo or tipo not in TIPOS:
        tipo, conf = detectar_tipo(texto, nome)
        if not tipo:
            return ("Não consegui identificar o tipo do contrato. Diga o tipo (compra e venda, locação, "
                    "prestação de serviços, comodato, doação, permuta, trabalho, confissão de dívida, "
                    "NDA ou contrato social).")
    nome = (nome or tipo).strip()
    chave = re.sub(r"[^a-z0-9_]+", "_", norm(nome)).strip("_") or tipo
    bib = _ler_biblioteca()
    ja = chave in bib
    bib[chave] = {
        "nome": nome, "tipo": tipo, "origem": str(origem) if origem else None,
        "atualizado": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "texto": texto,
    }
    _gravar_biblioteca(bib)
    campos = campos_do_modelo(texto)
    return (f"{'Atualizei' if ja else 'Guardei'} o modelo '{nome}' ({TIPOS[tipo]['nome']}) com "
            f"{len(campos)} campo(s) para preencher.")


def listar_modelos(tipo=None):
    bib = _ler_biblioteca()
    if not bib:
        return "A biblioteca de contratos está vazia. Me mande um contrato para eu salvar como modelo."
    linhas = []
    for chave, m in bib.items():
        if tipo and m.get("tipo") != tipo:
            continue
        n = len(campos_do_modelo(m.get("texto", "")))
        linhas.append(f"- {m.get('nome', chave)} ({TIPOS.get(m.get('tipo'), {}).get('nome', m.get('tipo'))}, "
                      f"{n} campos)")
    if not linhas:
        return f"Não tenho modelo de {TIPOS.get(tipo, {}).get('nome', tipo)}."
    return "Modelos disponíveis:\n" + "\n".join(sorted(linhas))


def apagar_modelo(nome):
    bib = _ler_biblioteca()
    alvo = re.sub(r"[^a-z0-9_]+", "_", norm(nome)).strip("_")
    for chave in list(bib):
        if chave == alvo or norm(bib[chave].get("nome", "")) == norm(nome):
            del bib[chave]
            _gravar_biblioteca(bib)
            return f"Modelo '{nome}' apagado."
    return f"Não encontrei o modelo '{nome}'."


def achar_modelo(tipo=None, nome=None):
    bib = _ler_biblioteca()
    if nome:
        alvo = re.sub(r"[^a-z0-9_]+", "_", norm(nome)).strip("_")
        for chave, m in bib.items():
            if chave == alvo or norm(m.get("nome", "")) == norm(nome):
                return chave, m
    if tipo:
        for chave, m in bib.items():
            if m.get("tipo") == tipo:
                return chave, m
    return None, None


# ============================================================
# PREENCHIMENTO
# ============================================================

def _valor(campo, dados):
    """Busca o valor do campo: exato, sem acento, por papel, ou automático."""
    if campo in dados and _txt(dados[campo]):
        return _txt(dados[campo])
    alvo = norm(campo)
    for k, v in dados.items():
        if norm(k) == alvo and _txt(v):
            return _txt(v)
    # {{nome}} -> procura nome_<papel> quando só há um papel preenchido
    if campo in ("nome", "cpf", "rg", "endereco", "nacionalidade", "estado_civil", "profissao"):
        candidatos = [k for k, v in dados.items() if norm(k).startswith(campo + "_") and _txt(v)
                      and not isinstance(v, (list, tuple))]
        if len(candidatos) == 1:
            return _txt(dados[candidatos[0]])
    # {{nome_1}} -> primeiro nome disponível
    m = re.match(r"^(.+?)_(\d+)$", campo)
    if m:
        base, i = m.group(1), int(m.group(2))
        cands = sorted(k for k in dados if re.match(r"^%s_\d+$" % re.escape(base), k) and _txt(dados[k]))
        if cands:
            return _txt(dados[cands[min(i, len(cands)) - 1]])
    # {{nome_locatario}} -> se só veio nome_2 (ou nome), usa ele
    m = re.match(r"^(nome|cpf|rg|cnpj|endereco|nacionalidade|estado_civil|profissao|email|telefone)_([a-z0-9_]+)$", campo)
    if m:
        base, papel = m.group(1), m.group(2)
        cands = sorted(k for k, v in dados.items()
                       if re.match(r"^%s_\d+$" % re.escape(base), k) and _txt(v))
        if cands:
            # nome_2 é o segundo nome da lista, não o do papel
            m2 = re.match(r"^.+?_(\d+)$", cands[-1])
            n = max(int(re.match(r"^.+?_(\d+)$", k).group(1)) for k in cands)
            if len(cands) >= n:
                pos = _posicao_papel(papel)
                if pos is None:
                    pos = 0
                if pos < n:
                    return _txt(dados.get("%s_%d" % (base, pos + 1)) or cands[min(pos, len(cands) - 1)])
        for k in (f"{base}_todos", "todos", base):
            v = dados.get(k)
            if _txt(v) and not isinstance(v, (list, tuple)):
                return _txt(v)
        if base == "nome":
            for k, v in dados.items():
                if norm(k) == "nome" and _txt(v):
                    return _txt(v)
    if campo in AUTOMATICOS:
        return AUTOMATICOS[campo]()
    return ""


_PAPEIS_CONHECIDOS = []


def _posicao_papel(papel):
    """Posição do papel na lista de papéis de algum tipo (locador=0, locatario=1...)."""
    for d in TIPOS.values():
        if papel in d["partes"]:
            return d["partes"].index(papel)
    return None


def _papeis_do_tipo(papeis_do_modelo):
    """Lista dos papéis de verdade (locador, locatario, vendedor...) do tipo do contrato."""
    for d in TIPOS.values():
        if any(p in papeis_do_modelo for p in d["partes"]):
            return list(d["partes"])
    # sem tipo conhecido: tira os campos (rg_, cpf_...) e fica com os nomes de papel
    resto = []
    for p in papeis_do_modelo:
        if p.split("_")[0] in ("rg", "cpf", "cnpj", "endereco", "nacionalidade", "estado", "profissao",
                               "email", "telefone", "nacionalidade"):
            continue
        resto.append(p)
    return resto


def _papeis_do_modelo(texto):
    """Papéis citados no modelo, na ordem em que aparecem (locador, locatario...)."""
    achados = []
    for m in RE_MARCADOR.finditer(texto or ""):
        campo = m.group(1)
        papel = campo[5:] if campo.startswith("nome_") else campo
        if papel and papel not in achados and papel not in ("__", "data", "valor"):
            achados.append(papel)
    return achados


def preencher(texto, dados):
    """
    Troca {{campo}} pelos valores. Devolve (texto_final, faltando, usados).
    Regras:
      * {{nome_locador}} / {{nome_locatario}}: cada papel recebe o seu nome
      * "todos": ["Fulano", "Beltrano"] distribui os nomes na ordem dos papéis
      * nome / nome_1 / nome_2 informados avulsos também são usados
      * campo sem valor vira uma linha para preencher à mão e entra em 'faltando'
    """
    faltando, usados = [], {}
    dados = {k: (list(v) if isinstance(v, (list, tuple)) else v) for k, v in (dados or {}).items()}
    seq = next(([ _txt(x) for x in dados[k] ] for k in ("todos", "nome_todos", "nomes", "partes")
                if isinstance(dados.get(k), (list, tuple)) and dados[k]), [])
    papeis = _papeis_do_modelo(texto)
    nomes = {}          # papel -> nome
    i_seq = [0]
    papeis_do_tipo = _papeis_do_tipo(papeis)

    def nome_do_papel(campo):
        papel = campo[5:]
        if papel in nomes:
            return nomes[papel]
        explicito = _txt(dados.get(campo))
        if not explicito:      # "Nome do locatário" / nome_locatario / locatario
            for k, v in dados.items():
                if norm(k) in (norm(campo), norm(papel)) and _txt(v):
                    explicito = _txt(v)
                    break
        if explicito:
            nomes[papel] = explicito
            return explicito
        # "nome_locatario" informado direto tem prioridade; depois a lista nome_1, nome_2...
        pos = papeis_do_tipo.index(papel) if papel in papeis_do_tipo else 0
        v = _txt(dados.get("nome_%d" % (pos + 1)))
        if v and v not in nomes.values():
            nomes[papel] = v
            return v
        for chave in ("nome", "nome_1"):
            v = _txt(dados.get(chave))
            if v and v not in nomes.values():      # não repete o nome de outro papel
                nomes[papel] = v
                return v
        if i_seq[0] < len(seq):
            nomes[papel] = seq[i_seq[0]]
            i_seq[0] += 1
            return nomes[papel]
        return None

    def troca(m):
        campo = m.group(1)
        if campo.startswith("nome_"):
            v = nome_do_papel(campo)
            if v:
                usados[campo] = v
                return v
        if campo == "nome" and seq:
            if i_seq[0] < len(seq):
                v = seq[i_seq[0]]
                i_seq[0] += 1
            else:
                v = _txt(dados.get("nome") or dados.get("nome_1"))
            if v:
                usados[campo] = v
                return v
        v = _valor(campo, dados)
        if v:
            usados[campo] = v
            return v
        if campo not in faltando and campo not in ("__",):
            faltando.append(campo)
        return "____________________"

    final = RE_MARCADOR.sub(troca, texto)
    final = final.replace("{{__}}", "_" * 55)
    return final, faltando, usados


def faltantes(texto, dados):
    """Lista o que ainda falta informar (sem gerar arquivo)."""
    _, falta, _ = preencher(texto, dados or {})
    return falta


# ============================================================
# GERAÇÃO DOS ARQUIVOS
# ============================================================

def _slug(t):
    s = re.sub(r"[^a-z0-9]+", "_", norm(t)).strip("_")
    return s or "contrato"


def _garantir_pasta():
    try:
        return pasta_documentos()
    except Exception:                       # sem permissão na pasta Documentos: fica ao lado do Delta
        GERADOS.mkdir(parents=True, exist_ok=True)
        return GERADOS


def _caminho_saida(titulo, formato, pasta=None):
    pasta = Path(pasta) if pasta else _garantir_pasta()
    pasta.mkdir(parents=True, exist_ok=True)
    base = f"{datetime.now():%Y%m%d_%H%M%S}_{_slug(titulo)}"
    ext = {"docx": ".docx", "txt": ".txt", "md": ".md", "rtf": ".rtf"}.get(formato, ".docx")
    return pasta / (base + ext)


def _escrever_docx(texto, destino, titulo="CONTRATO", estilo=None):
    import docx
    from docx.shared import Pt, Cm
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    e = estilo_valido(estilo)
    d = docx.Document()
    for s in d.sections:
        s.left_margin = s.right_margin = Cm(e["margem_cm"])
        s.top_margin = s.bottom_margin = Cm(e["margem_cm"])
    normal = d.styles["Normal"]
    normal.font.name = e["fonte"]
    normal.font.size = Pt(e["tamanho"])
    linhas = [l.rstrip() for l in texto.replace("\r\n", "\n").split("\n")]
    primeira = True
    for l in linhas:
        if not l.strip():
            d.add_paragraph("")
            continue
        p = d.add_paragraph()
        p.paragraph_format.space_after = Pt(e["espaco_depois"])
        p.paragraph_format.line_spacing = e["entrelinha"]
        p.paragraph_format.first_line_indent = Cm(e["primeira_linha_cm"])
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY if e["justificado"] else WD_ALIGN_PARAGRAPH.LEFT
        # título em maiúsculas e curto -> centralizado e em negrito
        if primeira and len(l) < 80 and l.strip() == l.strip().upper():
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.first_line_indent = Cm(0)
            r = p.add_run(l.strip())
            r.bold = e["titulo_negrito"]
            r.font.size = Pt(e["tamanho"] + 2)
            primeira = False
            continue
        primeira = False
        # "CLÁUSULA" / "1." no começo -> negrito
        m = re.match(r"^((?:CL[ÁA]USULA|CLAUSULA|PAR[ÁA]GRAFO)[^\n]{0,60}?[.:]|\d+(?:\.\d+)*\s*[-.)]?)\s*", l,
                     re.IGNORECASE)
        if m and len(m.group(0)) < 90:
            r = p.add_run(m.group(0).strip())
            r.bold = e["clausula_negrito"]
            p.add_run(" " + l[m.end():].strip())
        else:
            p.add_run(l.strip())
    d.save(str(destino))


# ============================================================
# ESTILO DO DOCUMENTO (a interface de customização mexe aqui)
# ============================================================
ESTILO_PADRAO = {
    "fonte": "Times New Roman",     # ou "Arial", "Calibri", "Georgia"
    "tamanho": 12,
    "entrelinha": 1.5,
    "margem_cm": 2.5,
    "justificado": True,
    "titulo_negrito": True,
    "clausula_negrito": True,
    "primeira_linha_cm": 0.0,       # recuo da primeira linha do parágrafo
    "espaco_depois": 6,
}


def estilo_valido(estilo):
    e = dict(ESTILO_PADRAO)
    if isinstance(estilo, dict):
        for k, v in estilo.items():
            if k in e and v not in (None, ""):
                e[k] = v
    try:
        e["tamanho"] = max(8, min(20, int(float(e["tamanho"]))))
        e["entrelinha"] = max(1.0, min(2.5, float(e["entrelinha"])))
        e["margem_cm"] = max(0.5, min(5.0, float(e["margem_cm"])))
        e["primeira_linha_cm"] = max(0.0, min(3.0, float(e["primeira_linha_cm"])))
        e["espaco_depois"] = max(0, min(24, int(float(e["espaco_depois"]))))
    except Exception:
        pass
    for k in ("justificado", "titulo_negrito", "clausula_negrito"):
        e[k] = bool(e[k])
    return e


def _normalizar_formato(formato):
    f = norm(formato or "docx")
    if f in ("word", "docx", "documento"):
        return "docx"
    if f in ("pdf",):
        return "pdf"
    if f in ("txt", "texto", "plain"):
        return "txt"
    if f in ("md", "markdown"):
        return "md"
    if f in ("rtf",):
        return "rtf"
    return "docx"


def gerar_arquivo(texto, titulo, formato="docx", pasta=None, estilo=None):
    """Grava o texto como docx/txt/md/rtf. Devolve o caminho."""
    fmt = _normalizar_formato(formato)
    if fmt == "pdf":
        # PDF precisa de biblioteca extra: entrega .docx (que também abre e imprime bem)
        fmt = "docx"
    destino = _caminho_saida(titulo, fmt, pasta)
    if fmt == "docx":
        try:
            _escrever_docx(texto, destino, titulo, estilo)
            return destino
        except ImportError:
            fmt = "rtf"          # sem python-docx: entrega RTF (o Word abre normalmente)
    if fmt == "rtf":
        corpo = texto.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")
        corpo = corpo.replace("\n", "\\par\n")
        destino = destino.with_suffix(".rtf")
        destino.write_text("{\\rtf1\\ansi\\ansicpg1252\\deff0{\\fonttbl{\\f0 Times New Roman;}}\n"
                           "\\f0\\fs24 " + corpo + "}", encoding="cp1252", errors="replace")
        return destino
    destino.write_text(texto, encoding="utf-8")
    return destino


# ============================================================
# OPERAÇÕES PRINCIPAIS (usadas pelas ferramentas do Delta)
# ============================================================

_TODOS_OS_CAMPOS = {c for d in TIPOS.values() for c in d["campos"]}
_NAO_E_DADO = {"arquivo", "caminho", "origem", "tipo", "titulo", "formato", "pasta", "salvar_modelo",
               "estilo", "preview", "rascunho", "modelo_texto",
              "nome_modelo", "instrucao", "substituicoes", "trocas", "alteracoes", "confirmar",
              "dados", "campos", "valores", "preencher", "informacoes", "texto"}


def _dados_de(args):
    """
    Junta os dados de preenchimento venham eles em 'dados'/{campo: valor} ou soltos.
    Entende também a forma "Nome do locador": "Fulano" (rótulo em português).
    """
    dados = {}
    if not isinstance(args, dict):
        return dados
    for k in ("dados", "campos", "valores", "preencher", "informacoes"):
        v = args.get(k)
        if isinstance(v, dict):
            dados.update({str(a): b for a, b in v.items()})
    for k, v in args.items():
        if k in _NAO_E_DADO:
            continue
        if isinstance(v, (str, int, float)) and _txt(v):
            dados.setdefault(k, _txt(v))
    # "Nome do locador" -> nome_locador
    for k in list(dados):
        campo = _campo_por_rotulo_livre(k) or _campo_por_chave(k)
        if campo and campo != k:
            dados.setdefault(campo, dados.pop(k))
    # "Valor do aluguel" / "Data de assinatura" -> valor_aluguel / data_assinatura
    for k in list(dados):
        if k in _TODOS_OS_CAMPOS:
            continue
        campo = re.sub(r"[^a-z0-9]+", "_", norm(k).replace(" do ", "_").replace(" da ", "_")
                       .replace(" de ", "_")).strip("_")
        campo = campo.replace("_do_", "_").replace("_da_", "_").replace("_de_", "_")
        if campo in _TODOS_OS_CAMPOS and campo not in dados:
            dados[campo] = dados.pop(k)
    return {k: v for k, v in dados.items() if _txt(v) or isinstance(v, (list, tuple))}


def _campo_por_chave(chave):
    """'valor_do_aluguel' -> 'valor_aluguel' quando o campo existe no dicionário de tipos."""
    c = re.sub(r"[^a-z0-9]+", "_", norm(chave)).strip("_")
    c = re.sub(r"_(do|da|de)_", "_", c)
    return c if c in _TODOS_OS_CAMPOS else None


def _campo_por_rotulo_livre(rotulo):
    """'Nome do locador', 'CPF do comprador', 'Valor do aluguel' -> nome_locador, cpf_comprador..."""
    n = norm(rotulo).replace(" do ", " ").replace(" da ", " ").replace(" de ", " ")
    n = re.sub(r"[^a-z0-9]+", "_", n).strip("_")
    n = n.replace("_do_", "_").replace("_da_", "_").replace("_de_", "_")
    for d in TIPOS.values():
        for p in d["partes"]:
            if n.endswith("_" + p):
                base = n[: -(len(p) + 1)]
                base = {"nome_completo": "nome", "nome": "nome", "documento": "cpf"}.get(base, base)
                return "%s_%s" % (base, p)
    return None


def _modelo_base(tipo=None, arquivo=None, instrucao="", args=None):
    """Decide de onde vem o texto base: arquivo do usuário > modelo da biblioteca."""
    if arquivo:
        texto, erro = ler_contrato(arquivo)
        if not texto:
            return None, None, f"Não consegui ler o contrato: {erro}"
        tipo_detectado, conf = detectar_tipo(texto, arquivo)
        return texto, (tipo or tipo_detectado), ""
    chave, m = achar_modelo(tipo, args.get("nome_modelo") if isinstance(args, dict) else None)
    if not m:
        # procura por palavra-chave na instrução
        t2, _ = detectar_tipo(instrucao)
        chave, m = achar_modelo(t2)
    if m:
        return m["texto"], (tipo or m.get("tipo")), ""
    # sem modelo salvo: usa o modelo padrão do tipo (o usuário pode sobrescrever depois)
    t3 = tipo or detectar_tipo(instrucao)[0]
    padrao = gerar_modelo_padrao(t3) if t3 else None
    if not padrao and t3:
        padrao = _MODELOS_PADRAO.get(t3)
    if padrao:
        return padrao, t3, ""
    nomes = ", ".join(sorted(v["nome"] for v in TIPOS.values()))
    return None, tipo, (f"Não tenho modelo de '{tipo or 'contrato'}' e nenhum arquivo foi indicado. "
                        f"Me mande um contrato (ou o caminho de um) para eu usar de base. "
                        f"Tipos que conheço: {nomes}.")


def _criar(args, tipo_forcado=None):
    arquivo = args.get("arquivo") or args.get("caminho") or args.get("origem") or ""
    tipo = tipo_forcado or args.get("tipo") or ""
    tipo = _tipo_por_nome(tipo) or tipo
    instrucao = args.get("instrucao") or ""
    dados = _dados_de(args)
    texto, tipo, erro = _modelo_base(tipo, arquivo, instrucao, args)
    if texto is None:
        return erro
    if arquivo:
        # contrato real do usuário: vira modelo automático (dados pessoais viram campos)
        texto = marcar_automaticamente(texto, tipo)
    nome_modelo = args.get("nome_modelo") or args.get("nome") or ""
    if args.get("salvar_modelo") and _txt(args.get("salvar_modelo")).lower() not in ("false", "nao", "não", "0"):
        nome_modelo = nome_modelo or (TIPOS.get(tipo, {}).get("nome") or "modelo")
        salvar_modelo(nome_modelo, texto, tipo, arquivo or "gerado pelo Delta")
    return _gerar_de_texto(texto, dados, args, tipo)


def _gerar_de_texto(texto, dados, args, tipo):
    final, falta, usados = preencher(texto, dados)
    titulo = args.get("titulo") or (TIPOS.get(tipo, {}).get("nome") if tipo else "Contrato")
    formato = _normalizar_formato(args.get("formato"))
    caminho = gerar_arquivo(final, titulo, formato, args.get("pasta"), args.get("estilo"))
    partes = [f"Contrato gerado: {caminho}"]
    if usados:
        partes.append(f"{len(usados)} campo(s) preenchido(s): " + ", ".join(f"{k}={v}" for k, v in usados.items())[:600])
    if falta:
        partes.append("Ficaram em branco (me passe esses dados para completar): " +
                      ", ".join(rotulo(c) for c in falta)[:400])
    partes.append("O arquivo original não foi alterado.")
    return "\n".join(partes)


def _tipo_por_nome(nome):
    if not nome:
        return None
    if nome in TIPOS:
        return nome
    n = norm(nome)
    for tipo, d in TIPOS.items():
        if n == norm(d["nome"]) or n in [norm(a) for a in d["apelidos"]]:
            return tipo
    t, conf = detectar_tipo("", nome)
    return t if conf >= 1.0 else None


def criar_contrato(args):
    return _criar(args)


def criar_contrato_compra_venda(args):
    return _criar(args, "compra_venda")


def criar_contrato_locacao(args):
    return _criar(args, "locacao")


def criar_contrato_servicos(args):
    return _criar(args, "prestacao_servicos")


def _substituicoes(args):
    """Aceita {campo: valor}, {"de": x, "para": y}, [[x, y], ...] ou "x => y; a => b"."""
    sub = {}
    for k in ("substituicoes", "trocas", "alteracoes", "campos", "dados", "valores"):
        v = args.get(k)
        if isinstance(v, dict):
            for a, b in v.items():
                if isinstance(b, dict) and ("de" in b or "para" in b):
                    sub[_txt(b.get("de") or a)] = _txt(b.get("para") or b.get("novo"))
                else:
                    sub[_txt(a)] = _txt(b)
        elif isinstance(v, list):
            for item in v:
                if isinstance(item, (list, tuple)) and len(item) >= 2:
                    sub[_txt(item[0])] = _txt(item[1])
                elif isinstance(item, dict):
                    de = _txt(item.get("de") or item.get("buscar") or item.get("antigo"))
                    para = _txt(item.get("para") or item.get("novo") or item.get("substituir"))
                    if de:
                        sub[de] = para
        elif isinstance(v, str) and "=>" in v:
            for par in re.split(r"[;\n]", v):
                if "=>" in par:
                    a, b = par.split("=>", 1)
                    sub[a.strip()] = b.strip()
    if not sub and isinstance(args.get("instrucao"), str):
        # "troque o CPF 123.456.789-00 por 987.654.321-00"
        for m in re.finditer(r"['\"]?(?:troque|substitua|altere|mude)\s+(?:o\s+|a\s+)?[^\"']{0,30}?"
                             r"['\"]([^\"']{3,80})['\"]\s*(?:por|para)\s*['\"]([^\"']{1,80})['\"]", norm(args["instrucao"])):
            sub[m.group(1)] = m.group(2)
    return {k: v for k, v in sub.items() if k}


def editar_contrato(args):
    """
    Troca SÓ os trechos pedidos de um contrato e salva uma cópia nova.
    Nunca altera o original. Se o contrato tiver {{campos}}, também preenche.
    """
    arquivo = args.get("arquivo") or args.get("caminho") or ""
    if not arquivo:
        return "Preciso do caminho do contrato que devo alterar."
    texto, erro = ler_contrato(arquivo)
    if not texto:
        return f"Não consegui ler o contrato: {erro}"
    tipo, _ = detectar_tipo(texto, arquivo)
    sub = _substituicoes(args)
    novo = texto
    feitas, nao_achadas = [], []
    for de, para in sub.items():
        if not de:
            continue
        if de in novo:
            novo = novo.replace(de, para)
            feitas.append(f"{de} -> {para}")
            continue
        # tolerante a acento/maiúscula e a espaços diferentes
        rx = re.compile(r"\s+".join(re.escape(p) for p in de.split()), re.IGNORECASE)
        novo2, n = rx.subn(para.replace("\\", r"\\"), novo)
        if n:
            novo, _ = novo2, feitas.append(f"{de} -> {para} (por semelhança)")
        else:
            nao_achadas.append(de)
    dados = _dados_de(args)
    dados.update({k: v for k, v in sub.items() if k in campos_do_modelo(novo)})
    if RE_MARCADOR.search(novo):
        novo, falta, _ = preencher(novo, dados)
    else:
        falta = []
    if novo == texto:
        return ("Não alterei nada: não encontrei os trechos pedidos no contrato. Trechos procurados: "
                + "; ".join(nao_achadas or list(sub)) + ". Leia o contrato e me passe o texto exato.")
    titulo = args.get("titulo") or f"{TIPOS.get(tipo, {}).get('nome', 'Contrato')} - alterado"
    formato = _normalizar_formato(args.get("formato"))
    caminho = gerar_arquivo(novo, titulo, formato, args.get("pasta"), args.get("estilo"))
    partes = [f"Cópia alterada salva em: {caminho}", "Troquei: " + "; ".join(feitas)[:600]]
    if nao_achadas:
        partes.append("Não achei: " + "; ".join(nao_achadas)[:300])
    if falta:
        partes.append("Ainda em branco: " + ", ".join(rotulo(c) for c in falta)[:300])
    partes.append("O contrato original ficou intacto.")
    return "\n".join(partes)


def preparar_contrato(args):
    """
    Dado um contrato (arquivo ou texto), diz o tipo, quais campos existem e o que
    ainda falta informar. Serve para o Delta perguntar os dados antes de gerar.
    """
    arquivo = args.get("arquivo") or args.get("caminho") or ""
    texto = args.get("texto") or ""
    if arquivo:
        texto, erro = ler_contrato(arquivo)
        if not texto:
            return f"Não consegui ler o contrato: {erro}"
    if not texto:
        return "Me passe o contrato (arquivo ou texto) para eu montar o modelo."
    tipo = _tipo_por_nome(args.get("tipo") or "") or detectar_tipo(texto, arquivo)[0]
    modelo = marcar_automaticamente(texto, tipo)
    campos = campos_do_modelo(modelo)
    dados = _dados_de(args)
    falta = faltantes(modelo, dados)
    linhas = [f"Tipo identificado: {TIPOS.get(tipo, {}).get('nome', tipo or 'não identificado')}."]
    linhas.append("Campos do contrato: " + ", ".join(rotulo(c) for c in campos) + ".")
    if falta:
        linhas.append("Falta você me informar: " + ", ".join(rotulo(c) for c in falta) + ".")
    else:
        linhas.append("Já tenho tudo para gerar o contrato.")
    if args.get("salvar_modelo") is not None and _txt(args.get("salvar_modelo")).lower() not in ("false", "nao", "não", "0", ""):
        nome = args.get("nome_modelo") or args.get("nome") or TIPOS.get(tipo, {}).get("nome") or "modelo"
        linhas.append(salvar_modelo(nome, modelo, tipo, arquivo or "colado pelo usuário"))
    return "\n".join(linhas)


def ler_contrato_texto(args):
    arquivo = args.get("arquivo") or args.get("caminho") or ""
    if not arquivo:
        return "Preciso do caminho do contrato."
    texto, erro = ler_contrato(arquivo)
    if not texto:
        return f"Não consegui ler o contrato: {erro}"
    tipo, conf = detectar_tipo(texto, arquivo)
    cab = (f"Tipo provável: {TIPOS.get(tipo, {}).get('nome', 'não identificado')} "
           f"(confiança {conf:.0%}).\n")
    campos = campos_do_modelo(texto)
    if campos:
        cab += "Campos {{...}}: " + ", ".join(campos) + "\n"
    limite = int(args.get("max_chars") or 12000)
    return cab + "\n" + texto[:limite]


def modelo_de_contrato(args):
    """Transforma um contrato do usuário em modelo salvo na biblioteca."""
    arquivo = args.get("arquivo") or args.get("caminho") or ""
    texto = args.get("texto") or ""
    if arquivo:
        texto, erro = ler_contrato(arquivo)
        if not texto:
            return f"Não consegui ler o contrato: {erro}"
    if not texto:
        return "Me passe o contrato (arquivo ou texto) para eu montar o modelo."
    tipo = _tipo_por_nome(args.get("tipo") or "") or detectar_tipo(texto, arquivo)[0]
    if not tipo:
        return ("Não identifiquei o tipo do contrato. Diga o tipo: " + ", ".join(sorted(TIPOS)) + ".")
    modelo = marcar_automaticamente(texto, tipo)
    nome = args.get("nome") or args.get("nome_modelo") or TIPOS[tipo]["nome"]
    return salvar_modelo(nome, modelo, tipo, arquivo or "colado pelo usuário")


def gerar_modelo_padrao(tipo):
    """Cria um modelo em branco do tipo pedido (quando não há biblioteca nem arquivo)."""
    tipo = _tipo_por_nome(tipo) or tipo
    d = TIPOS.get(tipo)
    if not d:
        return None
    return _MODELOS_PADRAO.get(tipo)


# ============================================================
# MODELOS PADRÃO (usados quando o usuário não tem um contrato base)
# ============================================================

_MODELOS_PADRAO = {
    "compra_venda": """CONTRATO DE COMPRA E VENDA

Pelo presente instrumento particular, de um lado como VENDEDOR, {{nome_vendedor}}, {{nacionalidade_vendedor}}, {{estado_civil_vendedor}}, {{profissao_vendedor}}, portador do RG nº {{rg_vendedor}} e do CPF nº {{cpf_vendedor}}, residente e domiciliado em {{endereco_vendedor}}; e de outro lado como COMPRADOR, {{nome_comprador}}, {{nacionalidade_comprador}}, {{estado_civil_comprador}}, {{profissao_comprador}}, portador do RG nº {{rg_comprador}} e do CPF nº {{cpf_comprador}}, residente e domiciliado em {{endereco_comprador}}, têm entre si justo e contratado o seguinte:

CLÁUSULA PRIMEIRA - DO OBJETO
O VENDEDOR vende ao COMPRADOR o bem: {{objeto}}, assim descrito: {{descricao_objeto}}.

CLÁUSULA SEGUNDA - DO PREÇO
O preço certo e ajustado é de {{valor_total}}, a ser pago da seguinte forma: {{forma_pagamento}}.

CLÁUSULA TERCEIRA - DA ENTREGA
O bem será entregue em {{prazo_entrega}}, livre de ônus, dívidas e gravames.

CLÁUSULA QUARTA - DAS DECLARAÇÕES
O VENDEDOR declara ser legítimo proprietário do bem e responder pela evicção de direito.

CLÁUSULA QUINTA - DO FORO
Fica eleito o foro da comarca de {{foro}} para dirimir qualquer questão oriunda deste contrato.

E por estarem justos e contratados, firmam o presente em duas vias de igual teor.

{{foro}}, {{data_assinatura}}.


_______________________________
{{nome_vendedor}} - VENDEDOR

_______________________________
{{nome_comprador}} - COMPRADOR
""",
    "locacao": """CONTRATO DE LOCAÇÃO

Pelo presente instrumento particular, de um lado como LOCADOR, {{nome_locador}}, {{nacionalidade_locador}}, {{estado_civil_locador}}, {{profissao_locador}}, RG nº {{rg_locador}}, CPF nº {{cpf_locador}}, residente em {{endereco_locador}}; e de outro lado como LOCATÁRIO, {{nome_locatario}}, {{nacionalidade_locatario}}, {{estado_civil_locatario}}, {{profissao_locatario}}, RG nº {{rg_locatario}}, CPF nº {{cpf_locatario}}, residente em {{endereco_locatario}}, ajustam o seguinte:

CLÁUSULA PRIMEIRA - DO OBJETO
O LOCADOR cede em locação ao LOCATÁRIO o imóvel: {{imovel}}, situado em {{endereco_imovel}}.

CLÁUSULA SEGUNDA - DO PRAZO
A locação é de {{prazo_locacao}}, contados da assinatura deste instrumento.

CLÁUSULA TERCEIRA - DO ALUGUEL
O aluguel mensal é de {{valor_aluguel}}, com vencimento no dia {{dia_vencimento}} de cada mês.

CLÁUSULA QUARTA - DO REAJUSTE
O aluguel será reajustado anualmente pelo índice {{indice_reajuste}}.

CLÁUSULA QUINTA - DA CAUÇÃO
O LOCATÁRIO entrega a título de caução o valor de {{valor_caucao}}.

CLÁUSULA SEXTA - DA MULTA
A infração de qualquer cláusula sujeitará a parte infratora à multa de {{valor_multa}}.

CLÁUSULA SÉTIMA - DO FORO
Fica eleito o foro de {{foro}}.

E por estarem assim justos, assinam o presente em duas vias.

{{foro}}, {{data_assinatura}}.


_______________________________
{{nome_locador}} - LOCADOR

_______________________________
{{nome_locatario}} - LOCATÁRIO
""",
    "prestacao_servicos": """CONTRATO DE PRESTAÇÃO DE SERVIÇOS

Pelo presente instrumento particular, de um lado como CONTRATANTE, {{nome_contratante}}, {{nacionalidade_contratante}}, {{estado_civil_contratante}}, {{profissao_contratante}}, RG nº {{rg_contratante}}, CPF nº {{cpf_contratante}}, residente em {{endereco_contratante}}; e de outro lado como CONTRATADO, {{nome_contratado}}, {{nacionalidade_contratado}}, {{estado_civil_contratado}}, {{profissao_contratado}}, RG nº {{rg_contratado}}, CPF nº {{cpf_contratado}}, residente em {{endereco_contratado}}, ajustam:

CLÁUSULA PRIMEIRA - DO OBJETO
O CONTRATADO prestará os seguintes serviços: {{objeto}} - {{descricao_servico}}.

CLÁUSULA SEGUNDA - DO PREÇO
Pelos serviços, o CONTRATANTE pagará {{valor_total}}, da seguinte forma: {{forma_pagamento}}.

CLÁUSULA TERCEIRA - DO PRAZO
Os serviços serão executados em {{prazo_execucao}}.

CLÁUSULA QUARTA - DAS OBRIGAÇÕES
O CONTRATADO executará os serviços com zelo técnico, respondendo pelos vícios do trabalho.

CLÁUSULA QUINTA - DO FORO
Fica eleito o foro de {{foro}}.

{{foro}}, {{data_assinatura}}.


_______________________________
{{nome_contratante}} - CONTRATANTE

_______________________________
{{nome_contratado}} - CONTRATADO
""",
    "comodato": """CONTRATO DE COMODATO

Pelo presente instrumento particular, {{nome_comodante}}, {{nacionalidade_comodante}}, {{estado_civil_comodante}}, {{profissao_comodante}}, RG nº {{rg_comodante}}, CPF nº {{cpf_comodante}}, residente em {{endereco_comodante}}, na qualidade de COMODANTE, e {{nome_comodatario}}, {{nacionalidade_comodatario}}, {{estado_civil_comodatario}}, {{profissao_comodatario}}, RG nº {{rg_comodatario}}, CPF nº {{cpf_comodatario}}, residente em {{endereco_comodatario}}, na qualidade de COMODATÁRIO, ajustam:

CLÁUSULA PRIMEIRA - DO OBJETO
O COMODANTE cede gratuitamente ao COMODATÁRIO o uso de: {{objeto}} - {{descricao_objeto}}.

CLÁUSULA SEGUNDA - DA GRATUIDADE
O empréstimo é gratuito, não podendo o COMODATÁRIO cobrar qualquer valor pelo uso.

CLÁUSULA TERCEIRA - DO PRAZO
O comodato vigorará por {{prazo_comodato}}.

CLÁUSULA QUARTA - DA RESTITUIÇÃO
Ao término, o COMODATÁRIO devolverá o bem no estado em que o recebeu, salvo desgaste natural.

CLÁUSULA QUINTA - DO FORO
Fica eleito o foro de {{foro}}.

{{foro}}, {{data_assinatura}}.


_______________________________
{{nome_comodante}} - COMODANTE

_______________________________
{{nome_comodatario}} - COMODATÁRIO
""",
    "doacao": """CONTRATO DE DOAÇÃO

Pelo presente instrumento particular, {{nome_doador}}, {{nacionalidade_doador}}, {{estado_civil_doador}}, {{profissao_doador}}, RG nº {{rg_doador}}, CPF nº {{cpf_doador}}, residente em {{endereco_doador}}, na qualidade de DOADOR, e {{nome_donatario}}, {{nacionalidade_donatario}}, {{estado_civil_donatario}}, {{profissao_donatario}}, RG nº {{rg_donatario}}, CPF nº {{cpf_donatario}}, residente em {{endereco_donatario}}, na qualidade de DONATÁRIO, ajustam:

CLÁUSULA PRIMEIRA - DO OBJETO
O DOADOR transfere gratuitamente ao DONATÁRIO: {{objeto}} - {{descricao_objeto}}.

CLÁUSULA SEGUNDA - DO VALOR
Para efeitos fiscais, o bem é estimado em {{valor_estimado}}.

CLÁUSULA TERCEIRA - DA ACEITAÇÃO
O DONATÁRIO declara aceitar a doação nos termos aqui previstos.

CLÁUSULA QUARTA - DO FORO
Fica eleito o foro de {{foro}}.

{{foro}}, {{data_assinatura}}.


_______________________________
{{nome_doador}} - DOADOR

_______________________________
{{nome_donatario}} - DONATÁRIO
""",
    "permuta": """CONTRATO DE PERMUTA

Pelo presente instrumento particular, {{nome_permutante_1}}, {{nacionalidade_permutante_1}}, {{estado_civil_permutante_1}}, {{profissao_permutante_1}}, RG nº {{rg_permutante_1}}, CPF nº {{cpf_permutante_1}}, residente em {{endereco_permutante_1}}, e {{nome_permutante_2}}, {{nacionalidade_permutante_2}}, {{estado_civil_permutante_2}}, {{profissao_permutante_2}}, RG nº {{rg_permutante_2}}, CPF nº {{cpf_permutante_2}}, residente em {{endereco_permutante_2}}, ajustam:

CLÁUSULA PRIMEIRA - DO OBJETO
O primeiro permutante entrega {{objeto_1}} - {{descricao_objeto_1}}; o segundo entrega {{objeto_2}} - {{descricao_objeto_2}}.

CLÁUSULA SEGUNDA - DA TORNA
As partes avaliam os bens como equivalentes, havendo torna de {{valor_torna}}.

CLÁUSULA TERCEIRA - DO FORO
Fica eleito o foro de {{foro}}.

{{foro}}, {{data_assinatura}}.


_______________________________
{{nome_permutante_1}}

_______________________________
{{nome_permutante_2}}
""",
    "trabalho": """CONTRATO DE TRABALHO

EMPREGADOR: {{razao_social_empregador}}, CNPJ nº {{cnpj_empregador}}, com sede em {{endereco_empregador}}.

EMPREGADO: {{nome_empregado}}, {{nacionalidade_empregado}}, {{estado_civil_empregado}}, {{profissao_empregado}}, RG nº {{rg_empregado}}, CPF nº {{cpf_empregado}}, residente em {{endereco_empregado}}.

As partes ajustam o seguinte:

CLÁUSULA PRIMEIRA - DA FUNÇÃO
O EMPREGADO exercerá a função de {{cargo}}, com as seguintes atribuições: {{descricao_funcoes}}.

CLÁUSULA SEGUNDA - DO SALÁRIO
O salário mensal será de {{salario}}.

CLÁUSULA TERCEIRA - DA JORNADA
A jornada de trabalho será de {{jornada}}.

CLÁUSULA QUARTA - DO INÍCIO E LOCAL
O contrato inicia em {{data_inicio}}, no local {{local_trabalho}}.

CLÁUSULA QUINTA - DO FORO
Fica eleito o foro de {{foro}}.

{{foro}}, {{data_assinatura}}.


_______________________________
{{razao_social_empregador}} - EMPREGADOR

_______________________________
{{nome_empregado}} - EMPREGADO
""",
    "confissao_divida": """CONFISSÃO DE DÍVIDA

Pelo presente instrumento particular, {{nome_devedor}}, {{nacionalidade_devedor}}, {{estado_civil_devedor}}, {{profissao_devedor}}, RG nº {{rg_devedor}}, CPF nº {{cpf_devedor}}, residente em {{endereco_devedor}}, na qualidade de DEVEDOR, confessa e reconhece dever a {{nome_credor}}, {{nacionalidade_credor}}, {{estado_civil_credor}}, {{profissao_credor}}, RG nº {{rg_credor}}, CPF nº {{cpf_credor}}, residente em {{endereco_credor}}, na qualidade de CREDOR, o seguinte:

CLÁUSULA PRIMEIRA - DO VALOR
O valor da dívida é de {{valor_divida}}.

CLÁUSULA SEGUNDA - DO PAGAMENTO
O pagamento será feito da seguinte forma: {{forma_pagamento}}, com vencimento em {{data_vencimento}}.

CLÁUSULA TERCEIRA - DA MULTA
O atraso sujeitará o DEVEDOR à multa de {{valor_multa}}.

CLÁUSULA QUARTA - DO FORO
Fica eleito o foro de {{foro}}.

{{foro}}, {{data_assinatura}}.


_______________________________
{{nome_devedor}} - DEVEDOR

_______________________________
{{nome_credor}} - CREDOR
""",
    "nda": """ACORDO DE CONFIDENCIALIDADE (NDA)

Pelo presente instrumento, {{nome_parte_reveladora}}, CPF/CNPJ nº {{cpf_parte_reveladora}}, com endereço em {{endereco_parte_reveladora}}, na qualidade de PARTE REVELADORA, e {{nome_parte_receptora}}, CPF/CNPJ nº {{cpf_parte_receptora}}, com endereço em {{endereco_parte_receptora}}, na qualidade de PARTE RECEPTORA, ajustam:

CLÁUSULA PRIMEIRA - DO OBJETO
As partes trocarão informações confidenciais relativas a: {{objeto}}.

CLÁUSULA SEGUNDA - DO SIGILO
A PARTE RECEPTORA obriga-se a não divulgar, copiar ou usar as informações para fins diversos do objeto.

CLÁUSULA TERCEIRA - DO PRAZO
O dever de sigilo vigorará por {{prazo_sigilo}}.

CLÁUSULA QUARTA - DA MULTA
O descumprimento sujeitará a parte infratora à multa de {{valor_multa}}.

CLÁUSULA QUINTA - DO FORO
Fica eleito o foro de {{foro}}.

{{foro}}, {{data_assinatura}}.


_______________________________
{{nome_parte_reveladora}} - PARTE REVELADORA

_______________________________
{{nome_parte_receptora}} - PARTE RECEPTORA
""",
    "cessao_direitos": """CONTRATO DE CESSÃO DE DIREITOS

Pelo presente instrumento particular, {{nome_cedente}}, {{nacionalidade_cedente}}, {{estado_civil_cedente}}, {{profissao_cedente}}, RG nº {{rg_cedente}}, CPF nº {{cpf_cedente}}, residente em {{endereco_cedente}}, na qualidade de CEDENTE, e {{nome_cessionario}}, {{nacionalidade_cessionario}}, {{estado_civil_cessionario}}, {{profissao_cessionario}}, RG nº {{rg_cessionario}}, CPF nº {{cpf_cessionario}}, residente em {{endereco_cessionario}}, na qualidade de CESSIONÁRIO, ajustam:

CLÁUSULA PRIMEIRA - DO OBJETO
O CEDENTE cede e transfere ao CESSIONÁRIO, de forma irrevogável e irretratável, os direitos sobre: {{objeto}} - {{descricao_objeto}}.

CLÁUSULA SEGUNDA - DO PREÇO
Pela cessão, o CESSIONÁRIO paga ao CEDENTE o valor de {{valor_total}}, da seguinte forma: {{forma_pagamento}}.

CLÁUSULA TERCEIRA - DA RESPONSABILIDADE
O CEDENTE declara que os direitos cedidos são livres de ônus e responde pela titularidade deles.

CLÁUSULA QUARTA - DO FORO
Fica eleito o foro de {{foro}}.

{{foro}}, {{data_assinatura}}.


_______________________________
{{nome_cedente}} - CEDENTE

_______________________________
{{nome_cessionario}} - CESSIONÁRIO
""",
    "parceria": """ACORDO DE PARCERIA

Pelo presente instrumento particular, {{nome_parte_1}}, CPF/CNPJ nº {{cpf_parte_1}}, com endereço em {{endereco_parte_1}}, e {{nome_parte_2}}, CPF/CNPJ nº {{cpf_parte_2}}, com endereço em {{endereco_parte_2}}, ajustam entre si o seguinte:

CLÁUSULA PRIMEIRA - DO OBJETO
As partes atuarão em parceria em: {{objeto}} - {{descricao_objeto}}.

CLÁUSULA SECUNDA - DAS OBRIGAÇÕES
Cada parte cumprirá as suas atribuições com boa-fé, transparência e comunicação prévia sobre qualquer mudança relevante.

CLÁUSULA TERCEIRA - DO VALOR E DA DIVISÃO
O valor envolvido na parceria é de {{valor_total}}, dividido da seguinte forma: {{forma_pagamento}}.

CLÁUSULA QUARTA - DO PRAZO
A parceria vigorará por {{prazo_execucao}}, renovável por acordo entre as partes.

CLÁUSULA QUINTA - DO FORO
Fica eleito o foro de {{foro}}.

{{foro}}, {{data_assinatura}}.


_______________________________
{{nome_parte_1}}

_______________________________
{{nome_parte_2}}
""",
    "contrato_social": """CONTRATO SOCIAL

{{razao_social}}, CNPJ nº {{cnpj}}, nome fantasia {{nome_fantasia}}, com sede em {{endereco_sede}}, constituída nos termos seguintes:

CLÁUSULA PRIMEIRA - DO OBJETO
A sociedade tem por objeto: {{objeto_social}}.

CLÁUSULA SEGUNDA - DO CAPITAL
O capital social é de {{capital_social}}, dividido entre os sócios.

CLÁUSULA TERCEIRA - DOS SÓCIOS
Sócio 1: {{nome_socio_1}}, CPF nº {{cpf_socio_1}}, residente em {{endereco_socio_1}}.
Sócio 2: {{nome_socio_2}}, CPF nº {{cpf_socio_2}}, residente em {{endereco_socio_2}}.

CLÁUSULA QUARTA - DA ADMINISTRAÇÃO
A sociedade será administrada por {{administrador}}.

CLÁUSULA QUINTA - DO PRAZO
O prazo de duração é de {{prazo_sociedade}}.

CLÁUSULA SEXTA - DO FORO
Fica eleito o foro de {{foro}}.

{{foro}}, {{data_assinatura}}.


_______________________________
{{nome_socio_1}}

_______________________________
{{nome_socio_2}}
""",
}


# ============================================================
# AJUDA (o que o Delta fala quando alguém pergunta "como faz contrato")
# ============================================================

def ajuda():
    tipos = ", ".join(sorted(d["nome"] for d in TIPOS.values()))
    return (
        "Consigo fazer contratos de duas formas. Primeira: você me mostra um contrato, eu guardo como modelo "
        "trocando os dados por campos e depois gero quantas versões quiser, só mudando o que você mandar. "
        "Segunda: eu já tenho modelos prontos para preencher. Tipos que conheço: " + tipos + ". "
        "Diga por exemplo: 'Delta, gera um contrato de locação para o João, aluguel de dois mil e quinhentos, "
        "imóvel na rua X'. Ou: 'Delta, lê esse contrato e troca só o CPF e o valor'."
    )


if __name__ == "__main__":      # teste rápido
    print(ajuda())
    print()
    print(listar_modelos())
