"""
Demonstração das correções propostas (Dev Exercício 1.3, tarefa 4).

Mostra, com números reais, o efeito de:
  Correção B — filtro de VIGÊNCIA: excluir a versão antiga (PROC-042 v1) do
               retrieval resolve a contradição de multiplicadores.
  Correção C — filtro de TIPO DE FONTE: para perguntas críticas, excluir o
               FAQ informal faz o documento normativo correto emergir.
  Correção D — LIMIAR DE CONFIANÇA: perguntas sem cobertura (<500kg) têm
               similaridade baixa; um limiar evita responder com chunk irrelevante.

(A Correção A — modelo de embeddings multilíngue — já está aplicada no
 pipeline; o efeito 2/6 -> 4/6 está documentado em dev-1.3-pipeline-rag.md.)
"""

from pipeline import search, TOP_K


def linha(c, traps=()):
    flag = ""
    if (c["doc_id"], c["secnum"]) in traps or (c["doc_id"], None) in traps:
        flag = "  <-- versão antiga / fonte informal"
    return (f"      #{c['rank']} sim={c['similarity']:.3f}  "
            f"{c['doc_id']} §{c['secnum'] or '-'} "
            f"[{c['tipo_fonte']}/{c['vigencia']}]{flag}")


print("=" * 72)
print("CORREÇÃO B — excluir versão antiga (vigencia != 'coexiste-antiga')")
print("=" * 72)
for q in ["Quanto custa o frete para 600kg para Manaus?",
          "Qual o multiplicador de frete para o Sudeste?"]:
    print(f"\n[{q}]")
    print("  ANTES (sem filtro):")
    for c in search(q):
        print(linha(c, traps=[("PROC-042", "2"), ("PROC-042", "2.1")]))
    print("  DEPOIS (filtro vigencia != coexiste-antiga):")
    for c in search(q, where={"vigencia": {"$ne": "coexiste-antiga"}}):
        print(linha(c))

print("\n" + "=" * 72)
print("CORREÇÃO C — para pergunta crítica, excluir FAQ informal")
print("=" * 72)
q = "Posso devolver carga perigosa?"
print(f"\n[{q}]")
print("  ANTES (sem filtro): FAQ domina o topo")
for c in search(q):
    print(linha(c, traps=[("FAQ-Atendimento", None)]))
print("  DEPOIS (filtro tipo_fonte != informal): documento normativo emerge")
for c in search(q, where={"tipo_fonte": {"$ne": "informal"}}):
    print(linha(c))

print("\n" + "=" * 72)
print("CORREÇÃO D — limiar de confiança para 'não encontrei'")
print("=" * 72)
THRESHOLD = 0.50
for q in ["Quanto custa o frete para 300kg para Salvador?",   # sem cobertura
          "Qual o prazo de devolução?"]:                       # com cobertura
    top = search(q, top_k=1)[0]
    decisao = ("RESPONDER" if top["similarity"] >= THRESHOLD
               else "NÃO ENCONTREI (escalar ao supervisor)")
    print(f"\n[{q}]  melhor sim={top['similarity']:.3f}  "
          f"(limiar={THRESHOLD}) -> {decisao}")
print("\nObs.: o range de similaridade do modelo multilíngue é comprimido; o")
print("limiar precisa de calibração empírica — valores absolutos de cosseno")
print("não são comparáveis entre modelos diferentes.")
