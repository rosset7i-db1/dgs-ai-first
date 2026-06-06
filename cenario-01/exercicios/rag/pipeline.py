"""
Pipeline de RAG mínimo — POC para a NovaTech (Dev Exercício 1.3).

Etapas implementadas:
  1. Ingestão   -> ingest()         : lê os 5 .md, faz chunking por seção,
                                       gera embeddings e grava no ChromaDB.
  2. Busca      -> search()         : embedding da pergunta -> top-k chunks
                                       mais similares (com score).
  3. Montagem   -> build_prompt()   : system prompt + chunks + pergunta.

Stack (toda gratuita/open-source):
  - sentence-transformers  -> embeddings locais (all-MiniLM-L6-v2)
  - ChromaDB               -> vector store local persistente
  - geração do LLM         -> feita manualmente no Claude (chat), colando
                              o prompt produzido por build_prompt()

Decisão de chunking (justificativa em dev-1.3-pipeline-rag.md, §"Chunking"):
  Chunking POR SEÇÃO (cabeçalho markdown), não por tamanho fixo.
  Motivo: as perguntas do atendente são factuais e pontuais; a resposta
  mora quase sempre em UMA seção autocontida (ex.: POL-001 §3.2 "Exceções").
  Corte fixo de N tokens partiria regras/exceções/tabelas ao meio.
  Cada chunk recebe um "breadcrumb" (Doc > Seção) embutido no texto, para
  ser semanticamente autossuficiente, e metadados (doc_id, versão, vigência,
  tipo de fonte) para citação e resolução de contradições por versão.
"""

import os
import re
import glob

import chromadb
from sentence_transformers import SentenceTransformer

# ---------------------------------------------------------------------------
# Configuração
# ---------------------------------------------------------------------------

HERE = os.path.dirname(os.path.abspath(__file__))
# Documentos ficam em cenario-01/1-pratica/ (dois níveis acima de projetinho/)
DOC_DIR = os.path.normpath(os.path.join(HERE, "..", "..", "1-pratica"))
DB_DIR = os.path.join(HERE, "chroma_db")             # vector store persistente
COLLECTION_NAME = "novatech_docs"
# Modelo de embeddings. Default: multilíngue (bom para PT-BR).
# A POC inicial usou 'all-MiniLM-L6-v2' (treinado em inglês) e o retrieval em
# português ficou ruim — ver problema #1 em dev-1.3-pipeline-rag.md. Trocar
# para o multilíngue foi a correção de maior impacto. Override via env var.
EMBED_MODEL_NAME = os.environ.get(
    "RAG_EMBED_MODEL", "paraphrase-multilingual-MiniLM-L12-v2"
)
TOP_K = 4

# Metadados por documento (vigência/tipo de fonte servem para citar e para
# tratar a contradição PROC-042 vs PROC-042-v2 no nível do dado, não só do LLM)
DOC_META = {
    "POL-001-politica-devolucao.md": {
        "doc_id": "POL-001", "versao": "3.1", "data": "2024-01-15",
        "tipo_fonte": "normativo", "vigencia": "vigente",
    },
    "PROC-042-frete-especial-v1.md": {
        "doc_id": "PROC-042", "versao": "1.0", "data": "2023-03-03",
        "tipo_fonte": "normativo", "vigencia": "coexiste-antiga",
    },
    "PROC-042-v2-frete-especial-revisado.md": {
        "doc_id": "PROC-042-v2", "versao": "2.0", "data": "2023-11-10",
        "tipo_fonte": "normativo", "vigencia": "coexiste-revisada",
    },
    "SLA-2024-tabela-sla-clientes.md": {
        "doc_id": "SLA-2024", "versao": "2024.1", "data": "2024-01-02",
        "tipo_fonte": "contratual", "vigencia": "vigente",
    },
    "FAQ-atendimento.md": {
        "doc_id": "FAQ-Atendimento", "versao": "nao-controlada", "data": "",
        "tipo_fonte": "informal", "vigencia": "nao-validado",
    },
}

_model = None


def get_model():
    """Carrega o modelo de embeddings uma única vez (lazy)."""
    global _model
    if _model is None:
        _model = SentenceTransformer(EMBED_MODEL_NAME)
    return _model


# ---------------------------------------------------------------------------
# 1. Chunking por seção
# ---------------------------------------------------------------------------

HEADER_RE = re.compile(r"^(#{1,3})\s+(.*)$")


def chunk_markdown(text, doc_id):
    """
    Divide um documento markdown em chunks por seção (## e ###).

    Mantém um "breadcrumb" hierárquico (## atual > ### atual) em cada chunk
    para que o trecho seja autocontido. Seções sem corpo (só cabeçalho, ex.:
    '## 3. Regras' antes de '### 3.1') não viram chunk próprio — seu título
    entra como breadcrumb dos filhos.
    """
    lines = text.splitlines()

    title = doc_id
    chunks = []
    cur_h2 = ""
    cur_h3 = ""
    buf = []
    cur_path = ""

    def flush():
        body = "\n".join(buf).strip()
        if body and cur_path:
            chunks.append((cur_path, body))

    for line in lines:
        m = HEADER_RE.match(line)
        if not m:
            buf.append(line)
            continue

        level = len(m.group(1))
        heading = m.group(2).strip()

        if level == 1:
            # título do documento — não cria chunk, vira contexto
            flush()
            buf = []
            title = heading
            cur_h2 = cur_h3 = ""
            cur_path = ""
        elif level == 2:
            flush()
            buf = []
            cur_h2 = heading
            cur_h3 = ""
            cur_path = heading
        else:  # level == 3
            flush()
            buf = []
            cur_h3 = heading
            cur_path = f"{cur_h2} > {heading}" if cur_h2 else heading
    flush()

    out = []
    for path, body in chunks:
        breadcrumb = f"Documento: {doc_id} — {title}\nSeção: {path}"
        embed_text = f"{breadcrumb}\n\n{body}"
        # nº de seção (ex.: '3.2') para avaliação de retrieval contra gabarito.
        # Usa a FOLHA do caminho (último segmento) — senão o número do pai
        # ('3. Regras') seria capturado no lugar do filho ('3.1. Prazo').
        secnum = ""
        leaf = path.split(" > ")[-1]
        msec = re.match(r"^(\d+(?:\.\d+)*)", leaf)
        if msec:
            secnum = msec.group(1)
        out.append({"section": path, "secnum": secnum, "body": body,
                    "embed_text": embed_text})
    return out


# ---------------------------------------------------------------------------
# Ingestão
# ---------------------------------------------------------------------------

def get_client():
    return chromadb.PersistentClient(path=DB_DIR)


def ingest(verbose=True):
    """Lê os 5 documentos, faz chunking, gera embeddings e grava no ChromaDB."""
    client = get_client()
    # recria a coleção do zero (idempotente para a POC); cosine como métrica
    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass
    collection = client.create_collection(
        name=COLLECTION_NAME, metadata={"hnsw:space": "cosine"}
    )

    model = get_model()

    ids, docs, metas, embed_inputs = [], [], [], []
    total_chunks = 0

    for fname, meta in DOC_META.items():
        path = os.path.join(DOC_DIR, fname)
        if not os.path.exists(path):
            if verbose:
                print(f"  [AVISO] não encontrado: {fname}")
            continue
        with open(path, encoding="utf-8") as f:
            text = f.read()

        chunks = chunk_markdown(text, meta["doc_id"])
        for i, ch in enumerate(chunks):
            cid = f"{meta['doc_id']}::{ch['secnum'] or i}"
            ids.append(cid)
            docs.append(ch["body"])
            embed_inputs.append(ch["embed_text"])
            metas.append({
                "doc_id": meta["doc_id"],
                "versao": meta["versao"],
                "data": meta["data"],
                "tipo_fonte": meta["tipo_fonte"],
                "vigencia": meta["vigencia"],
                "section": ch["section"],
                "secnum": ch["secnum"],
            })
        total_chunks += len(chunks)
        if verbose:
            print(f"  {meta['doc_id']:<14} -> {len(chunks)} chunks")

    embeddings = model.encode(embed_inputs, normalize_embeddings=True).tolist()
    collection.add(ids=ids, documents=docs, embeddings=embeddings, metadatas=metas)

    if verbose:
        print(f"\nIngestão concluída: {total_chunks} chunks de "
              f"{len(DOC_META)} documentos no ChromaDB ({DB_DIR}).")
    return collection


# ---------------------------------------------------------------------------
# 2. Busca
# ---------------------------------------------------------------------------

def search(question, top_k=TOP_K, where=None):
    """Recebe a pergunta, busca os top-k chunks mais similares e retorna
    [{rank, id, doc_id, section, similarity, tipo_fonte, vigencia, body}].

    `where` (opcional) aplica filtro de metadado no ChromaDB — usado nas
    correções (ex.: excluir versão antiga ou fonte informal). Ex.:
        where={"vigencia": {"$ne": "coexiste-antiga"}}
        where={"tipo_fonte": {"$ne": "informal"}}
    """
    client = get_client()
    collection = client.get_collection(COLLECTION_NAME)
    model = get_model()

    q_emb = model.encode([question], normalize_embeddings=True).tolist()
    res = collection.query(
        query_embeddings=q_emb, n_results=top_k, where=where,
        include=["documents", "metadatas", "distances"],
    )

    out = []
    for rank, (cid, doc, meta, dist) in enumerate(zip(
            res["ids"][0], res["documents"][0],
            res["metadatas"][0], res["distances"][0]), start=1):
        out.append({
            "rank": rank,
            "id": cid,
            "doc_id": meta["doc_id"],
            "section": meta["section"],
            "secnum": meta["secnum"],
            "tipo_fonte": meta["tipo_fonte"],
            "vigencia": meta["vigencia"],
            "similarity": round(1.0 - dist, 4),   # cosine: sim = 1 - distância
            "body": doc,
        })
    return out


# ---------------------------------------------------------------------------
# 3. Montagem de prompt
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """Você é o Assistente de Atendimento da NovaTech (logística).
Seu público são os ATENDENTES. Responda com base EXCLUSIVAMENTE nos trechos em
CONTEXTO. Regras:
1. Use apenas o que está em CONTEXTO; não use conhecimento externo.
2. Cite a fonte (documento + seção) ao final.
3. Nunca invente prazos, valores, multiplicadores ou tiers ausentes.
4. Antes de aplicar uma regra geral, verifique se há EXCEÇÃO aplicável ao caso
   da pergunta — se houver, a exceção prevalece.
5. Se a pergunta pede um valor final (ex.: R$) mas o CONTEXTO só traz um fator
   parcial (ex.: multiplicador, sem o valor base), entregue o que tem e declare
   o dado ausente; não apresente cálculo parcial como resposta completa.
6. Em conflito entre trechos: documento normativo/contratual > FAQ informal;
   entre versões, a de data de vigência mais recente; se restar dúvida, mostre
   ambas as versões com suas datas.
7. Se a informação não estiver em CONTEXTO, diga explicitamente que não
   encontrou e sugira escalar ao supervisor.
Responda em português formal, porém acessível."""


def build_prompt(question, chunks):
    """Monta o prompt completo (system + chunks recuperados + pergunta),
    pronto para colar no Claude."""
    blocos = []
    for c in chunks:
        tag = "FONTE INFORMAL (não validada)" if c["tipo_fonte"] == "informal" \
            else f"{c['tipo_fonte']} ({c['vigencia']})"
        blocos.append(
            f"[{c['doc_id']} — {c['section']} | {tag} | "
            f"similaridade={c['similarity']}]\n{c['body']}"
        )
    contexto = "\n\n---\n\n".join(blocos)
    return (
        f"{SYSTEM_PROMPT}\n\n"
        f"=== CONTEXTO (trechos recuperados) ===\n{contexto}\n\n"
        f"=== PERGUNTA DO ATENDENTE ===\n{question}\n"
    )


if __name__ == "__main__":
    ingest()
