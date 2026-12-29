# pr-council — Local PR & Release Readiness Council

Wieloagentowy system do lokalnego code review oparty o **Google ADK 2.0 (2.15+)**, własny serwer **MCP (`stdio`)** oraz **Agent Skills (*progressive disclosure*)**. Działa domyślnie na lokalnej Ollamie (`LiteLlm`), z możliwością przełączenia na chmurowe Gemini.

---

## Architektura (`google.adk.workflow.Workflow`)

```mermaid
flowchart TD
    S((START)) --> T["triage_diff (FunctionNode)"]
    T -->|empty| E["empty_diff_response (FunctionNode)"]
    T -->|docs_only| D["fast_docs_reviewer (LlmAgent + MCP)"]
    T -->|code_change| SEC["security_reviewer (LlmAgent + MCP + Skills)"]
    T -->|code_change| ARCH["architecture_reviewer (LlmAgent + MCP + Skills)"]
    T -->|code_change| TEST["test_impact_reviewer (LlmAgent + MCP + Skills)"]

    SEC --> J["join_reviews (JoinNode)"]
    ARCH --> J
    TEST --> J

    J --> SYN["pr_synthesizer (LlmAgent -> PRReviewReport)"]
    SYN --> CRIT["evidence_critic (LlmAgent -> CriticVerdict)"]
    CRIT --> GATE["review_gate (FunctionNode)"]

    GATE -->|"revise & iter < max"| SYN
    GATE -->|"done (approved OR iter >= max)"| FIN["finalize_report (FunctionNode)"]
```

### Kluczowe komponenty
* **Triage (`triage.py`)**: deterministyczny `FunctionNode` klasyfikujący diff na `empty`, `docs_only` lub `code_change` bez zużywania tokenów LLM.
* **Własny serwer MCP (`pr_council/mcp_server/`)**: izolowany, read-only serwer `git-inspector-mcp` (transport `stdio`, `mcp 2.x` `MCPServer`) z walidacją argumentów Git i ścieżek.
* **Równoległa Rada (`agents/council.py`)**: 3 niezależnych specjalistów (*Security*, *Architecture*, *Test Impact*) z osobnymi kluczami w `session.state`, dopasowanym `tool_filter` (Principle of Least Privilege) i wspólną barierą `JoinNode`.
* **Agent Skills (`pr_council/skills/`)**: `SkillToolset` w trybie `LAZY` — agenci widzą tylko krótkie metadane i dociągają pełną checklistę (`python-security`, `docker-compose-review`, `adk-patterns`) przez `load_skill` dopiero wtedy, gdy diff dotyczy danej technologii.
* **Hybrydowa pętla Krytyk–Rewizor (`agents/review_loop.py` + `review_gate.py`)**: `pr_synthesizer` składa ustrukturyzowany `PRReviewReport` (Pydantic v2), `evidence_critic` ocenia kompletność i spójność, a deterministyczny `review_gate` blokuje halucynowane ścieżki spoza diffu, wyłapuje sprzeczność `BLOCKER + APPROVE` i wymusza twardy limit iteracji (`max_iterations`).

---

## Uruchomienie (CLI)

Wymagania: Python 3.12+, `uv`, `git`, opcjonalnie `ruff` oraz uruchomiona lokalna Ollama (lub klucz API Gemini).

```bash
cd pr-council
uv sync

# Tryb on-demand (niezacommitowane zmiany w bieżącym working tree)
uv run pr-council --repo /sciezka/do/repo

# Tryb zakresu commitów / PR / release
uv run pr-council --repo /sciezka/do/repo --ref-range HEAD~1..HEAD

# Alternatywnie jako moduł Pythona:
uv run python -m pr_council.cli --repo /sciezka/do/repo --ref-range HEAD~1..HEAD
```

### Opcje `--ref-range`

Parametr `--ref-range` przyjmuje standardowy zapis zakresu rewizji z Gita (przekazywany do `git diff` i `git log` po walidacji bezpieczeństwa w `git_ops.py`):

| Wartość `--ref-range` | Co zostanie zreviewowane | Kiedy używać |
| :--- | :--- | :--- |
| *(brak flagi)* | Niezacommitowane zmiany w working tree (`git diff HEAD`: *staged* + *unstaged*) | Codzienne review **przed commitem** |
| `HEAD~1..HEAD` | Ostatni commit (lub `HEAD~3..HEAD` dla 3 ostatnich) | Szybki test / review po commicie |
| `main..HEAD` | Różnica między `main` a bieżącym branchem | Review całego feature brancha |
| `main...HEAD` *(3 kropki)* | Zmiany od wspólnego przodka (*merge-base*) — dokładnie tak jak diff w GitHub PR | **Tryb PR / CI** (ignoruje nowe commity, które doszły na `main`) |
| `v2.0.0..HEAD` | Wszystko od konkretnego taga do teraz | **Release readiness** przed nowym wydaniem |
| `<sha1>..<sha2>` | Zakres między dwoma konkretnymi hash'ami commitów | Dowolny historyczny zakres |

> [!NOTE]
> Walidacja w `pr_council/mcp_server/git_ops.py` akceptuje wyłącznie znaki `A-Za-z0-9._/^~@{}-` oraz odrzuca spacje i wartości zaczynające się od `-` (ochrona przed *Git argument injection*).

---

## Konfiguracja modelu (Ollama ↔ Gemini)

Sterowanie dostawcą i modelem odbywa się przez zmienne środowiskowe w `pr_council/config.py`:

| Zmienna | Domyślna wartość | Opis |
| :--- | :--- | :--- |
| `PR_COUNCIL_PROVIDER` | `ollama` | `ollama` (przez `LiteLlm`) lub `gemini` |
| `PR_COUNCIL_MODEL` | `qwen4-abliterated:128k` (Ollama) / `gemini-4-hydrogen` (Gemini) | Nazwa modelu |
| `PR_COUNCIL_OLLAMA_THINK` | `low` | Wartość `extra_body={"think": ...}` dla Ollamy (puste wyłącza) |
| `PR_COUNCIL_REPO_PATH` | `.` | Domyślne repo dla `adk eval` / `adk web` / serwera MCP |
| `PR_COUNCIL_REF_RANGE` | *(brak)* | Opcjonalny zakres Git dla `adk eval` / `adk web` |

Przykład przełączenia na Gemini:
```bash
PR_COUNCIL_PROVIDER=gemini PR_COUNCIL_MODEL=gemini-4-hydrogen \
  uv run pr-council --repo /sciezka/do/repo --ref-range HEAD~1..HEAD
```

---

## Serwer MCP `git-inspector-mcp`

Serwer można też uruchomić samodzielnie (transport `stdio`, logowanie wyłącznie na `stderr`):

```bash
uv run python -m pr_council.mcp_server.server --help
uv run python -m pr_council.mcp_server.server --repo /sciezka/do/repo
```

Wystawiane narzędzia (wszystkie z `ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True)`):
* `get_repo_context(ref_range)` — branch, `HEAD` sha, tryb oraz lista zmienionych plików ze statusem i statystyką linii.
* `get_diff(ref_range, file_path, max_chars=24000)` — unified diff całości lub pojedynczego pliku z bezpiecznym przycinaniem (`truncated`).
* `get_recent_commits(ref_range, limit=10)` — lista commitów (`sha`, `subject`, `author`).
* `run_lint_check(ref_range)` — `ruff check` wyłącznie na zmienionych, nieusuniętych plikach `.py`.

---

## Testy, jakość kodu i ewaluacja (`pytest` + `adk eval`)

### Szybkie testy deterministyczne (bez LLM, ~3 s)
```bash
uv run ruff check .
uv run pytest
```

Wszystkie testy jednostkowe i integracyjne (w tym roundtrip serwera MCP po `stdio`, `McpToolset`, walidacja schematów ewaluacyjnych oraz deterministyczne testy routingu, `JoinNode` i pętli Krytyk–Rewizor) działają lokalnie bez wywoływania zewnętrznych modeli LLM.

### Ewaluacja wieloagentowa (`adk eval`)
Ponieważ 3 recenzenci uruchamiają się równolegle, `evals/eval_config.json` używa `tool_trajectory_avg_score` w trybie **`ANY_ORDER`** z **`ignore_args: true`** (sprawdza użycie kluczowych narzędzi MCP i `load_skill` niezależnie od kolejności między równoległymi gałęziami, całkowicie lokalnie bez klucza Gemini API):

```bash
PR_COUNCIL_REPO_PATH=/sciezka/do/repo \
PR_COUNCIL_REF_RANGE=HEAD~1..HEAD \
uv run adk eval pr_council evals/pr_council.evalset.json \
  --config_file_path evals/eval_config.json \
  --print_detailed_results
```

---

## Struktura projektu

```text
pr-council/
├── BLUEPRINT.md               # Spec-First Blueprint + Starter Prompt pod własny stack
├── pyproject.toml
├── README.md
├── evals/
│   ├── eval_config.json       # konfiguracja adk eval (ANY_ORDER, ignore_args)
│   └── pr_council.evalset.json
├── pr_council/
│   ├── agent.py               # eksport root_agent dla adk eval / adk web
│   ├── config.py              # ustawienia + fabryka modeli Ollama / Gemini
│   ├── cli.py                 # runner CLI
│   ├── mcp_client.py          # fabryka ADK McpToolset + tool_filter
│   ├── mcp_server/
│   │   ├── models.py          # kontrakty Pydantic v2 narzędzi MCP
│   │   ├── git_ops.py         # bezpieczna logika Git + ruff
│   │   └── server.py          # serwer MCPServer (stdio)
│   ├── skills/                # Agent Skills (SKILL.md z YAML frontmatter)
│   │   ├── python-security/
│   │   ├── docker-compose-review/
│   │   └── adk-patterns/
│   ├── skills_loader.py       # loader + SkillToolset (LAZY)
│   ├── triage.py              # klasyfikacja diffu + FunctionNode
│   ├── review_models.py       # PRReviewReport, ReviewFinding, CriticVerdict
│   ├── review_gate.py         # deterministyczna bramka anty-halucynacyjna + limit iteracji
│   ├── agents/
│   │   ├── docs_reviewer.py   # fast_docs_reviewer
│   │   ├── council.py         # security / architecture / test_impact reviewers
│   │   └── review_loop.py     # pr_synthesizer + evidence_critic
│   └── workflow.py            # kompletny graf Workflow ADK 2.15
└── tests/                     # lustrzana struktura testów pytest
```
