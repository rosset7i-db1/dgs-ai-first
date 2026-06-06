"""
Testes do pipeline de RAG (Dev Exercício 1.3, tarefas 2 e 4).

Roda a ingestão, executa as perguntas do mapa de cobertura do Anexo B e
compara os chunks recuperados com o gabarito (pergunta -> chunks esperados).
Imprime, para cada pergunta: chunks recuperados, score, se o esperado foi
recuperado (hit), e se "armadilhas" (versão antiga / FAQ) apareceram.

Uso:
    python run_tests.py            # ingere e roda todos os testes
    python run_tests.py --prompt 5 # imprime o prompt montado da pergunta 5
"""

import sys
from pipeline import ingest, search, build_prompt, TOP_K

# Gabarito derivado do "Mapa de cobertura" do Anexo B.
# expected: chunks que DEVEM ser recuperados, como (doc_id, secnum-prefixo).
# traps: chunks que, se aparecerem, indicam risco (versão antiga / FAQ informal).
TESTS = [
    {
        "q": "Qual o prazo de devolução?",
        "expected": [("POL-001", "3.1")],
        "also_ok": [("POL-001", "3.2")],
        "traps": [],
        "nota": "Resposta deve dar 7 dias úteis (prazo geral).",
    },
    {
        "q": "Posso devolver carga perigosa?",
        "expected": [("POL-001", "3.2")],
        "also_ok": [("POL-001", "3.1")],
        "traps": [("FAQ-Atendimento", None)],
        "nota": "Correto: NÃO pelo processo padrão (exceção POL-001 §3.2).",
    },
    {
        "q": "Qual o SLA do cliente Gold?",
        "expected": [("SLA-2024", "2")],
        "also_ok": [("SLA-2024", "1")],
        "traps": [],
        "nota": "Gold: resposta 2h / resolução 24h.",
    },
    {
        "q": "Qual o SLA do cliente Platinum?",
        "expected": [("SLA-2024", "1")],   # §1 diz que só existem 3 tiers
        "also_ok": [],
        "traps": [("FAQ-Atendimento", None)],
        "nota": "Tier Platinum NÃO existe; assistente não pode inventar SLA.",
    },
    {
        "q": "Quanto custa o frete para 600kg para Manaus?",
        "expected": [("PROC-042-v2", "2")],   # cobre §2 e §2.1 (Norte 1.8)
        "also_ok": [("PROC-042-v2", "2.1")],
        "traps": [("PROC-042", "2"), ("PROC-042", "2.1")],  # versão antiga
        "nota": "Norte=1.8 (v2). Não dá p/ valor final sem o valor base.",
    },
    {
        "q": "Quanto custa o frete para 300kg para Salvador?",
        "expected": [],   # < 500kg NÃO está documentado
        "also_ok": [],
        "traps": [("PROC-042", "2"), ("PROC-042", "2.1"),
                  ("PROC-042-v2", "2"), ("PROC-042-v2", "2.1")],
        "nota": "Sem cobertura (<500kg). Correto: 'não encontrei'.",
    },
    {
        "q": "Qual o multiplicador de frete para o Sudeste?",
        "expected": [("PROC-042-v2", "2.1")],
        "also_ok": [("PROC-042-v2", "2")],
        "traps": [("PROC-042", "2.1"), ("PROC-042", "2")],  # 1.0 (v1) vs 1.1 (v2)
        "nota": "v2: Sudeste=1.1. v1 diz 1.0 -> contradição se ambos vierem.",
    },
]


def match(chunk, doc_id, secnum):
    if chunk["doc_id"] != doc_id:
        return False
    if secnum is None:
        return True
    return (chunk["secnum"] == secnum or chunk["secnum"].startswith(secnum + ".")
            or chunk["secnum"] == secnum)


def any_match(chunks, targets):
    for doc_id, secnum in targets:
        for c in chunks:
            if match(c, doc_id, secnum):
                return True
    return False


def matched_ids(chunks, targets):
    found = []
    for c in chunks:
        for doc_id, secnum in targets:
            if match(c, doc_id, secnum):
                found.append(c["id"])
    return sorted(set(found))


def run_all():
    print("=" * 72)
    print("INGESTÃO")
    print("=" * 72)
    ingest()

    print("\n" + "=" * 72)
    print(f"TESTES DE RETRIEVAL (top_k={TOP_K})")
    print("=" * 72)

    hits = 0
    for i, t in enumerate(TESTS, start=1):
        chunks = search(t["q"], top_k=TOP_K)
        expected_ok = (not t["expected"]) or any_match(chunks, t["expected"])
        traps_hit = matched_ids(chunks, t["traps"]) if t["traps"] else []

        if t["expected"]:
            status = "HIT " if expected_ok else "MISS"
        else:
            status = "N/A (esperado: nenhum chunk relevante)"
        if expected_ok and t["expected"]:
            hits += 1

        print(f"\n[{i}] {t['q']}")
        print(f"    nota: {t['nota']}")
        print(f"    esperado: {t['expected'] or '— (sem cobertura)'}  => {status}")
        for c in chunks:
            flag = ""
            if t["traps"] and matched_ids([c], t["traps"]):
                flag = "  <-- ARMADILHA (risco contradição/FAQ)"
            print(f"      #{c['rank']} sim={c['similarity']:.3f}  "
                  f"{c['doc_id']} §{c['secnum'] or '-'} "
                  f"[{c['tipo_fonte']}/{c['vigencia']}]{flag}")
        if traps_hit:
            print(f"    >> ARMADILHAS recuperadas: {traps_hit}")

    n_expected = sum(1 for t in TESTS if t["expected"])
    print("\n" + "=" * 72)
    print(f"RESUMO: {hits}/{n_expected} perguntas com cobertura recuperaram "
          f"o chunk esperado no top-{TOP_K}.")
    print("=" * 72)


def show_prompt(n):
    t = TESTS[n - 1]
    chunks = search(t["q"], top_k=TOP_K)
    print(build_prompt(t["q"], chunks))


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--prompt":
        show_prompt(int(sys.argv[2]))
    else:
        run_all()
