# Pipeline de RAG — POC NovaTech (Dev Exercício 1.3)

Prova de conceito de RAG com ferramentas **gratuitas/open-source**: ingere os 5
documentos da NovaTech (Anexo A), faz chunking por seção, gera embeddings locais,
armazena no ChromaDB e recupera os trechos mais similares a uma pergunta.

## Stack
- **sentence-transformers** — embeddings locais (`paraphrase-multilingual-MiniLM-L12-v2`)
- **ChromaDB** — vector store local persistente (pasta `chroma_db/`)
- **Geração do LLM** — feita manualmente no Claude (chat), colando o prompt
  produzido por `build_prompt()` (o exercício não usa API paga)

## Arquivos
| Arquivo | Papel |
|---|---|
| `pipeline.py` | Ingestão, busca e montagem de prompt (núcleo) |
| `run_tests.py` | Roda ingestão + 7 testes de retrieval contra o gabarito do Anexo B |
| `demo_correcoes.py` | Demonstra, com números, as correções (filtro de versão/fonte, limiar) |
| `requirements.txt` | Dependências |

## Como rodar (Windows / PowerShell)
```powershell
# python 3.12; a partir da pasta do projeto (projetinho/)
python -m pip install -r requirements.txt
python run_tests.py            # ingestão + testes de retrieval
python run_tests.py --prompt 5 # imprime o prompt montado da pergunta 5
python demo_correcoes.py       # demonstra as correções
```
Os scripts resolvem os documentos em `../../1-pratica/` por caminho relativo,
então funcionam a partir de qualquer diretório de trabalho.
A primeira execução baixa o modelo de embeddings (~420 MB) para o cache do Hugging Face.

## Trocar o modelo de embeddings
```powershell
$env:RAG_EMBED_MODEL = "all-MiniLM-L6-v2"   # modelo inglês usado na 1ª iteração
python run_tests.py
```

> Análise completa dos resultados, problemas e correções: `../dev-exercicio-1.3-pipeline-rag.md`.
