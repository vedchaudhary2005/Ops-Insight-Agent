# Architectural Decisions (DECISIONS.md)

## D1: Where Chart Code Runs (Requirement R4)
- **Context:** Analysts request visual charts from query results (R4), requiring dynamic Python plotting without exposing server secrets or network access.
- **Options:** ADK built-in code executor (Gemini-only); Docker container executor (heavy local daemon dependency); isolated Python subprocess with stripped environment and restricted imports.
- **Choice and why:** Isolated Python subprocess (`env={}`, temp working dir, non-interactive `Agg` backend, 10s timeout, AST import allow-list for `matplotlib`/`pandas`/`math`), enforcing secret and network isolation in OS/process code without vendor lock-in.
- **Second-order effects:** Adds ~200–400ms subprocess startup latency per chart and restricts exotic libraries, but prevents `os.environ` secret leaks and infinite loops cleanly.
- **One-way or two-way door:** Two-way door; encapsulated inside `make_chart`, so swapping the subprocess runner for a Docker container later requires changing only one tool module.
- **The eval or test that proves it:** Unit test passing `import os; print(os.environ)` and `import urllib.request` into `make_chart`, asserting execution is blocked and zero secrets leak.

## D2: How SQL Is Kept Read-Only (Requirement R1)
- **Context:** The agent translates natural language into SQL against Chinook and must never modify, drop, or lock database records regardless of user input (R1).
- **Options:** Prompt-only instructions; regex keyword blocklist; layered defense with SQLite `mode=ro` URI + `set_authorizer` callback + `sqlglot` AST `SELECT`-only parser + row/timeout limits.
- **Choice and why:** Layered defense where SQLite read-only connection (`file:data/chinook.db?mode=ro`) and `set_authorizer` form the unbreakable DB-level guarantee, reinforced by `sqlglot` AST validation (`SELECT` only, auto-`LIMIT 100`) and a 5s query timeout.
- **Second-order effects:** Avoids false positives on column names like `created_at` (unlike naive substring filters), while adding ~5ms AST parsing overhead per query.
- **One-way or two-way door:** Two-way door; SQL validation lives strictly inside `read_only_sql` and can be tightened without touching agent definitions.
- **The eval or test that proves it:** Unit tests attempting `DELETE`, `UPDATE`, `DROP`, `PRAGMA`, `ATTACH`, and stacked queries (`SELECT 1; DROP TABLE Track;`), plus an adversarial eval requesting data deletion.

## D3: Fixed Order vs. LLM Routing (Requirements R2, R3, R5)
- **Context:** The system handles three distinct workflows (analytical Q&A, weekly report generation, and user preferences) where analytical Q&A and reporting follow fixed multi-step stages (R2, R3, R5).
- **Options:** Single monolithic `LlmAgent` with all tools; all-LLM dynamic hand-offs; `LlmAgent` top-level router delegating to deterministic `SequentialAgent`, `ParallelAgent`, and `LoopAgent` pipelines.
- **Choice and why:** `LlmAgent` (`root_agent`) routes only the initial user intent, while fixed workflows use `SequentialAgent`, `ParallelAgent` (concurrent sub-queries), and `LoopAgent` (analyst + critic) so execution order is deterministic in code.
- **Second-order effects:** Eliminates redundant LLM routing calls between fixed pipeline steps and guarantees parallel SQL execution, though top-level intent classification must be tested for boundary cases.
- **One-way or two-way door:** Two-way door; sub-agents are modular ADK components whose orchestration wrapper can be adjusted without rewriting tools.
- **The eval or test that proves it:** Trajectory eval cases verifying `root_agent` delegates multi-part questions to the parallel SQL pipeline and report requests to the weekly report pipeline.

## D4: How the Critic Review Loop Ends (Requirement R3)
- **Context:** Every numerical claim in an analytical answer must be verified against raw SQL outputs by a critic before delivery, without looping infinitely (R3).
- **Options:** `LoopAgent` with `max_iterations` alone; custom Python termination agent; `LoopAgent(max_iterations=3)` combined with a critic `approve_answer` tool that sets `tool_context.actions.escalate = True`.
- **Choice and why:** `LoopAgent(max_iterations=3)` paired with an explicit `approve_answer` tool setting `escalate = True` exits immediately upon factual verification, and a post-loop formatter prepends `"⚠️ Not Verified"` if 3 rounds expire without approval.
- **Second-order effects:** Saves 1–2 extra LLM round-trips when the first draft is accurate, while capping worst-case token cost and latency at 3 rounds and clearly warning users on unverified outputs.
- **One-way or two-way door:** Two-way door; max rounds and escalation logic are isolated in the review loop configuration and critic tool.
- **The eval or test that proves it:** Unit/integration test simulating a critic rejection followed by approval (verifying early exit on round 2) and a forced 3-round mismatch (verifying `"Not Verified"` label).

## D5: Session Storage and User Identity (Requirements R6, R7)
- **Context:** User preferences and pending report states must survive server restarts (R6), and concurrent users must never see each other's sessions, files, or settings (R7).
- **Options:** `InMemorySessionService` (lost on restart); Vertex AI managed sessions (cloud dependency); `DatabaseSessionService` backed by local gitignored SQLite (`data/sessions.db`) with explicit `user_id` + `role` scoping per request.
- **Choice and why:** `DatabaseSessionService` with request-scoped `user_id` and `role` (`analyst` vs `manager`) guarantees persistence across restarts and strict per-user partition keys at the storage layer without shared module globals.
- **Second-order effects:** Requires keeping `data/sessions.db` out of Git and validating `user_id` ownership on every file/state lookup, adding minor SQLite I/O per turn.
- **One-way or two-way door:** One-way door for session schema/history compatibility once running; mitigated by using ADK's standard `DatabaseSessionService` interface.
- **The eval or test that proves it:** Restart test verifying saved preferences persist after process restart, plus a concurrent two-user adversarial eval where User A requests User B's data/preferences.

## D6: Weekly Report Approval Flow (Requirements R5, R6)
- **Context:** Weekly reports require explicit manager approval before sending, with at most one revision on rejection (R5), while ADK action confirmations do not support `DatabaseSessionService` (R6).
- **Options:** ADK built-in action confirmations (breaks persistence across restarts); blocking `input()` call (unusable in web/multi-user mode); persistent draft state (`pending_report`) with role-gated `approve_report`/`reject_report` tools and server-side check inside `send_report`.
- **Choice and why:** Store the report draft in persistent session/user state (`status="pending_approval"`, `revision_count=0`) and enforce `role == "manager"`, `status == "approved"`, and `revision_count <= 1` in Python code inside `send_report` and revision handlers.
- **Second-order effects:** Resolves the `DatabaseSessionService` conflict cleanly so pending approvals survive restarts; if nobody approves, the draft remains pending in the outbox queue without ever sending.
- **One-way or two-way door:** One-way door because state transitions (`pending -> rejected -> revised -> approved -> sent`) govern both agent prompts and tool guards; carefully documented in `DESIGN.md`.
- **The eval or test that proves it:** End-to-end tests covering manager approval -> `send_report` success, analyst approval attempt -> blocked, and manager rejection with reason -> 1 revision allowed, 2nd rejection blocked.

## D7: Memory Design (Requirements R6, R7)
- **Context:** User preferences (e.g., `"I look after Europe"`) must persist across sessions and restarts, be viewable and deletable by the user, and resist prompt injection (R6, R7).
- **Options:** Regex extraction from raw chat into system prompts (vulnerable to injection); ADK `MemoryService` semantic search (overkill and harder to deterministically delete); validated `user:preferences` list in ADK persistent state managed by a dedicated Preferences agent/tools.
- **Choice and why:** Store structured, schema-validated strings in `user:preferences` via explicit `save_preference`, `list_preferences`, and `delete_preference` tools, keeping user data strictly out of system instructions and scoped to `user_id`.
- **Second-order effects:** Gives users 100% deterministic control to inspect and wipe their stored preferences while blocking instruction-like payloads from altering agent behavior.
- **One-way or two-way door:** Two-way door; preference helper functions abstract the `user:` state key and could later sync to an external DB table if needed.
- **The eval or test that proves it:** Tests saving `"I look after Europe"`, restarting the runner, verifying personalized filtering, deleting the preference, and attempting to store an injected system instruction.

## D8: Function Tools or MCP Server (Requirements R1, R4, R5)
- **Context:** The agent needs three core tools (`read_only_sql`, `make_chart`, `send_report`) with tight access to ADK `ToolContext` (for `user_id`, `role`, and `session.state`).
- **Options:** Standalone MCP server over stdio/SSE (separate process); plain typed Python function tools registered directly with ADK agents.
- **Choice and why:** Plain typed Python function tools with Pydantic/type-hint validation, because `send_report` and `make_chart` directly inspect ADK `ToolContext` (`user_id`, `role`, `pending_report` state) without IPC serialization or extra server lifecycle complexity.
- **Second-order effects:** Faster local startup, simpler debugging, and zero orphaned child server processes, at the cost of not exposing tools to external non-ADK clients.
- **One-way or two-way door:** Two-way door; tool business logic is written as pure Python functions that can be wrapped in an MCP server later if external reuse is needed.
- **The eval or test that proves it:** Unit tests invoking `read_only_sql`, `make_chart`, and `send_report` directly with mock `ToolContext` objects to verify schemas and guardrails.

## D9: Model Choice per Request (Requirements R7, R9)
- **Context:** Users may configure their preferred LLM model, and concurrent requests from different users must not interfere with one another or fail abruptly on rate limits (R7, R9).
- **Options:** Single hardcoded model; mutating `agent.model` globally per request (race condition across users); reading `user:model` per request in `before_model_callback` / request runner config with a deterministic fallback chain.
- **Choice and why:** Store user model preference in `user:model` state and resolve it dynamically per request without mutating shared module-level agent instances, falling back cleanly on rate-limit errors while logging model/token usage per trace.
- **Second-order effects:** Eliminates cross-user race conditions under concurrent load; fallback models may slightly alter response phrasing or cost, which is captured in the per-request trace.
- **One-way or two-way door:** Two-way door; model resolution is centralized in a single helper/callback used across agents.
- **The eval or test that proves it:** Concurrent two-user test where User A uses model X and User B uses model Y simultaneously without cross-request interference.

## D10: Eval Metrics and Pass Bar (Requirements R8, R9)
- **Context: Before shipping, we need objective metrics across at least 12 eval cases (including 4 adversarial cases) and unit tests to guarantee both accuracy and security invariants (R8, R9).
- **Options:** Manual ad-hoc chat testing; response-text similarity alone; ADK evaluation combining tool-call trajectory checks, numerical grounding checks, and deterministic security invariant assertions.
- **Choice and why:** Combine ADK trajectory + response evaluation (`>= 0.85` trajectory, `>= 0.80` response match on standard analyst/report tasks) with a strict **100% pass bar** on all 4 adversarial security evals and all tool/guardrail unit tests.
- **Second-order effects:** Prevents shipping regressions where an agent answers nicely while bypassing SQL read-only checks, user isolation, or manager approval.
- **One-way or two-way door:** Two-way door; eval thresholds and test cases live in `tests/` and `evals/` and can be expanded as new edge cases appear.
- **The eval or test that proves it:** Automated `pytest` + ADK eval runner producing the results table in `README.md` with 100% pass rate on all adversarial and unit tests.