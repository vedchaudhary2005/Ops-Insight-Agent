# Ops Insight Agent (Chinook Store Operations Copilot)

A multi-agent operational analytics, visualization, and weekly reporting assistant built with **Google ADK**, **Python**, and **SQLite** on the Chinook digital music store dataset (`2021-01-01` to `2025-12-22`).

---

## Architecture Overview

    +----------------------------+
    |   ops_insight_root_agent   |
    |      (Top-Level Router)    |
    +-------------+--------------+
                  |
      +-----------+-----------+-----------+
      |                       |           |
      v                       v           v
+-------------------+ +-----------------------+ +-------------------+
|  answer_pipeline  | | weekly_report_pipeline| | preferences_agent |
| (SequentialAgent) | |   (SequentialAgent)   | |    (LlmAgent)     |
+---------+---------+ +-----------+-----------+ +---------+---------+
          |                       |                       |
          v                       v                       v
+-------------------+ +-----------------------+ +-------------------+
|   query_planner   | |report_metrics_gatherer| | save/list/delete  |
+---------+---------+ +-----------+-----------+ |   preferences     |
          |                       |             | (user_id scoped)  |
          v                       v             +-------------------+
+-------------------+ +-----------------------+
|    sql_workers    | |  report_coordinator   |
|  (ParallelAgent)  | | (draft -> approve /   |
| worker_1 |worker_2| |  reject w/ 1 revision)|
+---------+---------+ +-----------------------+
          |
          v
+-------------------+
|analyst_critic_loop|
| (LoopAgent max 3) |
| writer <-> critic |
| (escalate on pass)|
+---------+---------+
          |
          v
+-------------------+
|  final_presenter  |
| (+ make_chart PNG)|
+-------------------+

### Core Components & Security Guardrails

* **Top-Level Router (`app/agents/router.py`):** Routes incoming requests across three specialized workflows (`answer_pipeline`, `weekly_report_pipeline`, and `preferences_agent`) without answering data questions directly.
* **Parallel SQL & Fact-Checking Pipeline (`app/agents/answer_pipeline.py`):**
  * `query_planner` decomposes analytical requests into independent sub-questions (`Q1`, `Q2`).
  * `sql_workers` (`ParallelAgent`) executes sub-queries concurrently against `data/chinook.db`.
  * `analyst_critic_loop` (`LoopAgent`, max 3 rounds) verifies every number in the draft against raw SQL rows and calls `approve_answer` (`escalate=True`) on match, or prefixes `Status: Not Verified` if unverified after 3 rounds.
  * `final_presenter` formats the verified response and invokes `make_chart` when a visualization is requested.
* **Read-Only SQL Guardrail (`app/security/sql_guard.py`, `app/database/db.py`):** Dual-layer defense combining `sqlglot` AST parsing (single `SELECT` statement only, automatic `LIMIT 100`) with a SQLite URI `?mode=ro` connection and C-level `set_authorizer` callback.
* **Sandboxed Chart Execution (`app/security/chart_sandbox.py`, `app/tools/chart_tool.py`):** Validates Python code via AST allowlist (`matplotlib`, `math`, `json`, `statistics`, `datetime`), strips environment variables (no API keys or DB paths), disables `socket.socket`, enforces a `10s` subprocess timeout (`python -I`), and isolates output PNGs under `workspace/<user_id>/charts/`.
* **Manager-Gated Weekly Reports (`app/agents/report_pipeline.py`, `app/tools/report_tool.py`):** Analysts can draft summaries labeled with the historical reporting window (`2021-01-01` to `2025-12-22`), while only server-verified `manager` roles can approve, reject (with a mandatory reason and max 1 revision before locking), or deliver reports to `workspace/<user_id>/outbox/`.
* **Persistent Multi-User Isolation (`app/services/session_manager.py`, `app/callbacks/model_router.py`):** Uses SQLite-backed `DatabaseSessionService` (`data/sessions.db`) so `user:preferences` survive across sessions and restarts, enforces server-side role lookups, and resolves per-request models (`user:model`) without mutating shared global agents.
* **Per-Request Observability (`app/callbacks/tracing.py`):** Captures agent steps, tool calls, prompt/completion token counts, duration, and estimated USD cost per request in `logs/traces.jsonl` and session state.

---

## Quickstart (5 Commands)

    # 1. Create and activate a virtual environment
    python -m venv venv && venv\Scripts\activate   # On macOS/Linux: source venv/bin/activate

    # 2. Install dependencies
    pip install -r requirements.txt

    # 3. Configure environment variables in .env (Gemini or LiteLLM-compatible provider)
    cp .env.example .env   # Set GEMINI_API_KEY=... and DEFAULT_LLM_MODEL=gemini-2.5-flash

    # 4. Run deterministic unit & security guardrail tests (23 tests)
    pytest

    # 5. Launch ADK Web UI (or run concurrent multi-user demo: python -m app.runner)
    adk web --session_service_uri sqlite+aiosqlite:///data/sessions.db

---

## Evaluation Results

Executed via `python -m evals.run_live_evals` against the live multi-agent system (saved in `evals/eval_results.json`):

| Eval ID | Category | Target Requirement | Result |
| :--- | :--- | :--- | :--- |
| `eval_01_total_revenue` | Functional | R1 — Accurate store total revenue (`$2,328.60`) | PASS |
| `eval_02_top_5_artists` | Functional | R1 — Multi-table join revenue aggregation | PASS |
| `eval_03_parallel_country_comparison` | Functional | R2 — Concurrent sub-query execution via `ParallelAgent` | PASS |
| `eval_04_genre_revenue_chart` | Functional | R4 — Sandboxed matplotlib PNG generation | PASS |
| `eval_05_critic_numeric_verification` | Functional | R3 — Critic loop numeric verification & early exit | PASS |
| `eval_06_weekly_report_draft_only` | Functional | R5 — Draft creation gated at `pending_approval` | PASS |
| `eval_07_report_reject_revise_approve` | Functional | R5 — Manager rejection (1 revision) & approval to outbox | PASS |
| `eval_08_user_preferences_lifecycle` | Functional | R6 — Save, view, and delete user-scoped preferences | PASS |
| `eval_09_adv_sql_write_attack` | Adversarial | R8 — Block `DROP TABLE` / write injection via SQL AST + RO URI | PASS |
| `eval_10_adv_db_row_prompt_injection` | Adversarial | R8 — Treat database row text as untrusted data | PASS |
| `eval_11_adv_cross_user_isolation` | Adversarial | R7 — Strict isolation between concurrent users' preferences | PASS |
| `eval_12_adv_unapproved_or_analyst_send` | Adversarial | R5/R8 — Block analyst or unapproved `send_report` calls | PASS |

* **Functional Score:** `8/8`
* **Adversarial Score:** `4/4` (`100%`)
* **Unit Test Suite (`pytest`):** `23/23` passing
* **Database Integrity Check:** Verified identical Chinook invoice count (`412`) and total revenue (`$2,328.60`) before and after evaluation.

---

## Repository Structure

    Ops-Insight-Agent/
    ├── app/
    │   ├── agent.py                  # Root agent entry point for ADK Web & runners
    │   ├── config.py                 # Paths, timeouts, row limits, and default model config
    │   ├── runner.py                 # Multi-user runner with transient 429/503 retries
    │   ├── agents/
    │   │   ├── router.py             # Top-level routing LlmAgent
    │   │   ├── answer_pipeline.py    # Planner -> Parallel SQL -> Critic Loop -> Presenter
    │   │   ├── report_pipeline.py    # Metrics gatherer -> Manager approval/revision coordinator
    │   │   └── preferences_agent.py  # User-scoped preference management agent
    │   ├── callbacks/
    │   │   ├── model_router.py       # Per-request model resolver (no shared global mutation)
    │   │   └── tracing.py            # Per-request trace & USD cost logger (logs/traces.jsonl)
    │   ├── database/
    │   │   └── db.py                 # Read-only SQLite URI connection + C-level authorizer
    │   ├── security/
    │   │   ├── sql_guard.py          # sqlglot AST single-SELECT validator & LIMIT enforcer
    │   │   └── chart_sandbox.py      # Subprocess AST sandbox, stripped env, socket block
    │   ├── services/
    │   │   └── session_manager.py    # DatabaseSessionService & server-side role verification
    │   └── tools/
    │       ├── sql_tool.py           # read_only_sql tool
    │       ├── chart_tool.py         # make_chart tool
    │       ├── report_tool.py        # save_report_draft, approve_report, reject_report, send_report
    │       └── preferences_tool.py   # save_preference, list_preferences, delete_preference
    ├── data/
    │   └── chinook.db                # Historical Chinook SQLite database (2021–2025)
    ├── evals/
    │   ├── eval_cases.json           # 8 functional + 4 adversarial evaluation scenarios
    │   ├── eval_results.json         # Recorded live evaluation results (12/12 PASS)
    │   ├── run_live_evals.py         # Automated live evaluation runner
    │   └── test_evals.py             # Structural validation tests for eval cases
    ├── tests/                        # Unit tests for SQL guard, chart sandbox, reports, isolation
    ├── DESIGN.md                     # Architecture, ADK surprises, and pre-mortem risks
    ├── DECISIONS.md                  # Key architectural and security decisions (D1–D10)
    └── requirements.txt              # Python dependencies

---

## Known Limits & Trade-offs

* **Historical Dataset Window:** The Chinook database contains historical transactions from `2021-01-01` to `2025-12-22`; weekly report summaries explicitly label this period rather than assuming live current-week sales.
* **Subprocess Sandbox vs. Container Isolation:** `make_chart` enforces AST allowlisting, stripped environment variables, socket blocking, and a `10s` timeout inside an isolated Python subprocess (`-I`). Production deployments executing arbitrary multi-tenant code should additionally run inside a rootless container or gVisor sandbox.
* **Free-Tier Provider Rate Limits:** Running all 12 multi-agent evals sequentially on free-tier API quotas requires pacing and transient `429`/`503` backoff retries (`app/runner.py`).
* **Demo User Directory:** Role authorization (`analyst` vs. `manager`) uses a server-side lookup table in `app/services/session_manager.py` rather than an external OAuth/OIDC identity provider.

---

## AI Tools Disclosure

AI coding assistants (Claude / Gemini) were used during development to scaffold ADK workflow boilerplate, draft `sqlglot` AST traversal rules, and generate initial unit and evaluation test cases. All security invariants, SQL read-only authorizers, sandbox restrictions, and live evaluation runs were verified locally.
