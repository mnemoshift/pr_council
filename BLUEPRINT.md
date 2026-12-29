# Agent Blueprint: PR Council - Local Multi-Agent Code Review (Spec-First Reference)

> **Jak używać tego pliku?**  
> To repozytorium jest działającą implementacją referencyjną lokalnej, wieloagentowej rady recenzenckiej Git PR zbudowanej na **Google ADK 2.15+**, własnym serwerze **MCP (`stdio`)**, **Agent Skills (`LAZY`)** i lokalnej **Ollamie (`LiteLlm`)**.  
> **Nie musisz kopiować mojego kodu 1:1.** Jeśli Twój zespół pracuje w TypeScript, Go, Javie, Terraformie albo Rust, ma inne zasady bezpieczeństwa, inny linter (`eslint`, `golangci-lint`, `clippy`) lub chce podpiąć inne narzędzia MCP - **odpal swojego agenta kodującego (Antigravity, Claude Code, OpenCode, Codex) w tym repozytorium i przekaż mu poniższą specyfikację oraz Starter Prompt.**

---

## 1. Starter Prompt dla Twojego Agenta Kodującego

Skopiuj i wklej na start nowej sesji w katalogu tego repozytorium:

```text
Przeczytaj dokładnie pliki BLUEPRINT.md, README.md oraz strukturę pr_council/ w tym repozytorium.
To jest architektura referencyjna lokalnego, wieloagentowego systemu Code Review opartego o Google ADK 2.15+, własny serwer MCP (read-only) i Agent Skills.

Zanim napiszesz pierwszą linię kodu, zadaj mi 5 krótkich pytań o mój projekt i zespół:
1. W jakim stosie technologicznym pracujemy (np. TypeScript/Next.js, Go, Java, Python, Terraform) i jaki linter / analizator statyczny ma uruchamiać serwer MCP?
2. Jakie 3-4 perspektywy recenzenckie są dla nas krytyczne (np. Security, Performance, SQL/Migrations, API Backwards Compatibility, Test Impact)?
3. Jakie skille domenowe (checklisty SKILL.md) mamy dołączyć jako progressive disclosure pod nasz stack?
4. Jakiego modelu LLM chcemy używać (lokalna Ollama / vLLM / Gemini / Claude) i czy kod ma obowiązkowo zostać w 100% lokalnie?
5. W jakim trybie chcemy to uruchamiać (lokalne CLI przed commitem, Git hook, czy integracja z CI/GitHub PR)?

Na podstawie moich odpowiedzi zaproponuj plan adaptacji i zbuduj moją wersję projektu.
WARUNEK KRYTYCZNY: musisz bezwzględnie zachować wszystkie 6 Niezmienników Architektonicznych (Invariants 1-6) opisanych w BLUEPRINT.md oraz napisać deterministyczne testy jednostkowe pytest (bez wywołań LLM) dla każdego zabezpieczenia i routingu grafu.
```

---

## 2. Cel Biznesowy i Problem (Co ten system rozwiązuje)

Jeden uniwersalny prompt „zrób mi code review tego PR-a” wrzucony do dużego okna czatu ma cztery strukturalne wady:
1. **Rozmycie uwagi (Lost in the Middle):** Jeden agent próbuje jednocześnie sprawdzić bezpieczeństwo, architekturę, lintera i pokrycie testami - w efekcie część realnych błędów znika.
2. **Prywatność kodu (NDA / IP):** Wysyłanie firmowego diffu do darmowych lub publicznych API chmurowych często odpada ze względów bezpieczeństwa.
3. **Marnowanie tokenów i czasu:** Puste zmiany albo poprawka jednej literówki w `README.md` nie potrzebują całej orkiestry modeli.
4. **Halucynacje i niespójne werdykty:** Model potrafi wymyślić ścieżkę pliku spoza diffu albo wstawić werdykt `APPROVE` mimo krytycznego `BLOCKER`-a.

`pr-council` rozwiązuje to grafem `Workflow` w Google ADK 2.15+, własnym izolowanym serwerem MCP `git-inspector-mcp`, leniwym dociąganiem checklist (`SkillToolset`) oraz deterministyczną bramką anty-halucynacyjną w Pythonie (`review_gate.py`).

---

## 3. Architektura Warstwowa (Moduły do Adaptacji)

| Warstwa | Implementacja referencyjna w tym repo | Co podmieniasz pod swój zespół |
| :--- | :--- | :--- |
| **Deterministyczny Triage** | `pr_council/triage.py` (`FunctionNode`: `empty` / `docs_only` / `code_change`) | Rozszerzenia plików dokumentacji, konfiguracji lub dodatkowe ścieżki routingu (np. `infra_only`, `migrations`) |
| **Własny serwer MCP (read-only)** | `pr_council/mcp_server/` (`git-inspector-mcp`: `get_repo_context`, `get_diff`, `get_recent_commits`, `run_lint_check` z `ruff`) | Podmiana `ruff` na Twój linter (`eslint`, `golangci-lint`, `mypy`, `semgrep`) lub dodanie narzędzia `get_file_context` |
| **Klient MCP + Least Privilege** | `pr_council/mcp_client.py` (`McpToolset` z `tool_filter` per agent) | Dopasowanie listy dozwolonych narzędzi dla każdego recenzenta osobno |
| **Agent Skills (LAZY)** | `pr_council/skills/` (`python-security`, `docker-compose-review`, `adk-patterns`) | Własne checklisty `SKILL.md` (np. `sql-migrations`, `react-security`, `terraform-iam`, `go-concurrency`) |
| **Równoległa Rada + JoinNode** | `pr_council/agents/council.py` + `workflow.py` (`security`, `architecture`, `test_impact` -> `JoinNode`) | Role specjalistów dopasowane do Twojej domeny (każdy zapisuje wynik pod własny `output_key` w `session.state`) |
| **Pętla Krytyk-Rewizor + Bramka** | `pr_council/agents/review_loop.py` + `review_gate.py` + `review_models.py` | Pola raportu Pydantic (`PRReviewReport`), dodatkowe reguły twarde w `validate_draft_deterministically`, limit `max_iterations` |
| **Model i Ewaluacja** | `config.py` (`Ollama` <-> `Gemini`), `tests/` (30 testów `pytest`), `evals/` (`adk eval` w trybie `ANY_ORDER`) | Twój lokalny model w `PR_COUNCIL_MODEL` i własny przypadek testowy w `evals/` |

---

## 4. Niezmienniki Architektoniczne (Invariants - ZAKAZ USUWANIA)

Każda adaptacja tego blueprintu pod dowolny stack MUSI spełniać wszystkie 6 poniższych reguł:

### Invariant 1: Deterministyczny Triage przed Pierwszym Wywołaniem LLM
* Pierwszy węzeł grafu (`triage_diff`) musi być czystym `FunctionNode` w kodzie (zero tokenów LLM).
* Puste repozytorium (`empty`) kończy przebieg natychmiast. Zmiany wyłącznie w dokumentacji (`docs_only`) omijają ciężką radę 3 agentów i lecą szybką ścieżką (`fast_docs_reviewer`).
* Blokujące I/O (wywołania `git` / subprocess) wewnątrz asynchronicznego węzła musi być delegowane przez `asyncio.to_thread(...)`, aby nie zamrażać pętli zdarzeń.

### Invariant 2: Read-Only MCP z Twardą Walidacją Wejścia i Higieną `stdio`
* Serwer MCP uruchamiany w transporcie `stdio` **nigdy nie wypisuje logów na `stdout`** (wyłącznie `stderr`), ponieważ `stdout` przenosi ramki JSON-RPC.
* Wszystkie narzędzia MCP muszą być jawnie oznaczone jako `read_only_hint=True, destructive_hint=False`.
* Żaden argument przekazywany do `git` lub lintera nie może pochodzić z `shell=True`. Każdy `ref_range` i `file_path` musi przejść walidację: brak prefiksu `-` (ochrona przed *Git argument injection*), biała lista znaków, zakaz ścieżek absolutnych oraz sprawdzenie `.resolve().is_relative_to(repo_root)` (ochrona przed *path traversal*).
* Każdy `subprocess.run` musi mieć jawny, skończony `timeout`, a `get_diff` musi mieć twardy limit znaków (`max_chars`) z flagą `truncated`.

### Invariant 3: Zasada Najmniejszych Uprawnień (`tool_filter`) i Izolacja Stanu
* Nie dawaj każdemu agentowi wszystkich narzędzi MCP. Każdy specjalista dostaje tylko swój podzbiór przez `McpToolset(..., tool_filter=...)` (np. recenzent dokumentacji i bezpieczeństwa nie potrzebuje lintera ani historii commitów).
* Równoległe gałęzie zapisują swoje raporty pod rozłącznymi kluczami `output_key` w `session.state` (`security_report`, `architecture_report`, `test_report`), a synteza startuje dopiero za jawną barierą `JoinNode`.
* Zamykanie procesów potomnych MCP (`await runner.close()`) musi być zagwarantowane w bloku `finally`.

### Invariant 4: Progressive Disclosure zamiast Gigantycznego Promptu (`SkillToolset` LAZY)
* Zamiast doklejać kilkustronicowe checklisty do każdego promptu systemowego, skille domenowe muszą być ładowane leniwie (`SkillDiscoveryMode.LAZY`).
* Agent widzi najpierw krótkie metadane (`name` + `description`) i dociąga pełną treść `SKILL.md` przez `load_skill` wyłącznie wtedy, gdy diff faktycznie dotyka danej technologii.

### Invariant 5: Deterministyczna Bramka Anty-Halucynacyjna i Ograniczona Pętla (`review_gate`)
* Nigdy nie polegaj wyłącznie na drugim LLM-ie (`evidence_critic`) jako jedynym strażniku jakości.
* Po krytyku musi stać deterministyczny `FunctionNode` (`review_gate`), który w kodzie weryfikuje twarde niezmienniki:
  1. Każdy `finding.file_path` z raportu `PRReviewReport` musi istnieć w rzeczywistej liście `changed_file_paths` z `git diff`.
  2. Obecność jakiegokolwiek `BLOCKER`-a wyklucza werdykt `APPROVE`.
  3. Cykliczna krawędź `review_gate -> pr_synthesizer` ma bezwzględny limit iteracji (`max_iterations`) zapisany w `session.state`, gwarantujący brak nieskończonej pętli.

### Invariant 6: Dwupoziomowa Weryfikacja (Szybki `pytest` + Równoległy `adk eval`)
* **Poziom 1 (Deterministyczny, 0 zł, bez LLM):** Zestaw testów `pytest` pokrywający walidację `git_ops` (argument injection, path traversal), pełny roundtrip serwera MCP po `stdio`, `tool_filter`, ładowanie skilli, routing `Workflow`, `JoinNode` oraz pętlę `review_gate`.
* **Poziom 2 (Behawioralny dla grafów równoległych):** `adk eval` skonfigurowany z `match_type: "ANY_ORDER"` i `ignore_args: true` - ponieważ równolegli agenci wywołują narzędzia w niedeterministycznej kolejności, porównanie `EXACT` lub `IN_ORDER` dawałoby fałszywe alarmy.

---

## 5. Pułapki z Życia (Czego Uniknąć przy Wdrożeniu)

1. **`print()` lub logger na `stdout` w serwerze MCP (`stdio`):** Jedna przypadkowa linijka wypisana na standardowe wyjście niszczy protokół JSON-RPC i kończy się zagadkowym zawieszeniem klienta MCP. Zawsze konfiguruj logging na `sys.stderr`.
2. **Brak `ANY_ORDER` w `adk eval` przy `fan-out`:** W pojedynczym agencie (jak `home-ops-analyst`) wystarcza `IN_ORDER`. Przy 3 równoległych specjalistach w `Workflow` wywołania `get_diff`, `run_lint_check` i `load_skill` przeplatają się losowo między gałęziami - dopiero `ANY_ORDER` z `ignore_args: true` daje stabilny, deterministyczny sygnał jakości.
3. **Nadmierne „myślenie” lokalnego modelu (Ollama thinking overhead):** Przy 14 wywołaniach modelu w jednym przebiegu wieloagentowym bez ograniczenia głębokości rozumowania czas rośnie lawinowo. Przekazanie `extra_body={"think": "low"}` (konfigurowalne przez `PR_COUNCIL_OLLAMA_THINK`) utrzymuje rozsądny balans jakości i latencji.
4. **Git argument injection przez `ref_range`:** Samo unikanie `shell=True` nie wystarczy, jeśli użytkownik lub model poda wartość zaczynającą się od `-` (np. `--output=/tmp/x`). Zawsze odrzucaj argumenty zaczynające się od myślnika i rozdzielaj ścieżki plików separatorem `--`.
5. **Wyciek procesów potomnych MCP:** Jeśli nie wywołasz `await runner.close()` w `finally`, podprocesy serwera `git-inspector-mcp` potrafią zostać w tle po zakończeniu skryptu CLI.
