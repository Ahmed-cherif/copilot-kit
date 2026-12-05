# travelops-min — runnable core of MASTER-BUILD-BOOK.md

This is the **executable subset** of the reference: the deterministic parts that decide money and
authority, extracted so they can be tested without a model, a database or OPA.

| Module | Book section | What it proves |
|---|---|---|
| `app/domain/models.py` | §5.1 | the closed vocabulary (decisions, reasons, states) |
| `app/domain/states.py` | §5.2 | illegal transitions are impossible |
| `app/domain/perdiem.py`, `rules.py` | §3.3 | per-diem, visa, lead time, approval chain |
| `app/intake/contract.py` | §5.6 | the execution contract |
| `app/intake/checks.py` | §5.7 | secrets block, PII flags, injection is recorded not obeyed |
| `app/intake/extractor.py` | §5.8 | a slot without a quoted span is dropped |
| `app/intake/questions.py` | §5.9 | one grouped question, then escalate |
| `app/intake/gate.py` | §5.10 | accept / clarify / escalate / reject |
| `app/orchestrator/planner.py` | §6.2 | bounded, budgeted branch plan |
| `app/orchestrator/synthesis.py` | §6.5 | the verifier refuses an evidence-free dossier |
| `app/analytics/metrics.py`, `text_to_sql.py` | §10.1-10.2 | metric layer + AST guard |

```bash
python -m venv .venv && . .venv/bin/activate
pip install pydantic pytest sqlglot
pytest -q
```

What is **not** here (and why): LangGraph, LangSmith, OPA, Postgres, Redis, FastAPI. Those need
services; they are specified in §6, §7, §11, §12 and are exercised by the manifests and CI in §12.8.
