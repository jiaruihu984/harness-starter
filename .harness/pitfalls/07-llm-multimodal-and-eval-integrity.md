# Pitfalls 07 — LLM Budgets, Context Rollover, Fallback & Eval Integrity (`INV-07`)

> Read before modifying token estimators, multi-turn agent loops, model fallback chains, rule guards, or offline/online evaluation gates.

### `PF-22` — Raw Base64 Binary Payloads Inflating Token Budgets (30–100×)
- **Severity**: `L0 Blocker`
- **Anti-Pattern**: Calling `request.model_dump_json()` to estimate prompt tokens when messages contain `ImagePart.data_b64` or binary attachments.
- **Why It Happens**: A ~500 KB screenshot serializes to ~640 KB base64 (~160,000 fake text tokens vs ~1,600 real vision tokens), falsely tripping budget limits and long-prompt cost multipliers.
- **Safe Primitive**: Strip binary `data_b64` fields before text token estimation and add an explicit fixed token cost per image/media part.

### `PF-23` — Stripping Active-Turn Provider `echo` / Thinking Tokens on Context Rollover
- **Severity**: `L0 Blocker`
- **Anti-Pattern**: Clearing `echo=None` across **all** surviving messages when rolling over old turns to fit the context window.
- **Why It Happens**: DeepSeek (`reasoning_content`), Anthropic (`thinking` blocks), and Gemini (`thought_signature`) reject requests with HTTP 400 if the active tool-calling turn's `assistant(tool_calls)` message loses its provider echo metadata.
- **Safe Primitive**: Only clear `echo=None` on messages strictly **before** the last `user` message; preserve `echo` on the active turn.

### `PF-24` — Candidate-Dependent Evaluation Target Sets & Fallback Chain Pinning
- **Severity**: `L0 Blocker`
- **Anti-Pattern**:
  1. Filtering evaluation outcomes by a state predicate (`b.declared is None`) that depends on the candidate parameter vector `theta` being scored — biases fitting (dropping negative log-loss terms for free) and crashes paired gate checks (`olds.keys() != news.keys()`).
  2. Falling back from `chain[0]` to `chain[1]` for the primary writer while leaving child helpers (`ws.visual.gw`) pinned to the dead `chain[0]`.
  3. Routing prompt/rule guards only against `"page"` rules while ignoring `"planner"` and `"assistant"` user preferences.
- **Safe Primitive**: Freeze the evaluation target ID set once under a fixed baseline before scoring candidates; propagate active fallback gateway `g` to all child steps; route rule guards by the exact consumer role(s) each prompt key affects.

### `PF-25` — Accidental `Theta(N^3)` Substring / Monotonic Counter Leaks
- **Severity**: `L1 Major`
- **Anti-Pattern**: Generating all `O(N^2)` contiguous token substrings when only shortest-prefix match matters (single 4,000-char query → GB-scale OOM), or incrementing a DOM/SVG element cap counter (`++marks > MAX_MARKS`) without decrementing on element disposal.
- **Safe Primitive**: `break` on first qualifying length (reducing `Theta(N^3)` to `O(N)`); pair every counter increment with a `dispose()` decrement hook.
