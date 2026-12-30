# Pitfalls 04 — Untrusted Input, Parsers, XSS & Shell/Sandbox Escapes (`INV-04`)

> Read before modifying any file parser, URL fetcher, search/image adapter, markdown/HTML renderer, subprocess launcher, or sandbox.

### `PF-12` — Unstripped `\x00` NUL Bytes Crashing Postgres Persistence
- **Severity**: `L0 Blocker`
- **Anti-Pattern**: Stripping `\x00` in the HTTP middleware and PDF body parser, while forgetting PPTX slides/notes, PDF bookmarks/outlines, URL fetchers, OCR/layout workers (MinerU/Docling), web search hits, and external image metadata.
- **Why It Happens**: PostgreSQL `TEXT` and `JSONB` reject `\x00` with `DataError` / `UntranslatableCharacter`, crashing turns, imports, and trace sinks.
- **Safe Primitive**: Strip `\x00` at ONE shared text-ingestion boundary AND run a parameterized fuzz test feeding `\x00` into every registered parser/tool.
- **Mechanical Sensor**: `harness/checks/test_templates/test_parser_fuzz_invariants.py`.

### `PF-13` — Zip-Bomb Bypass via Untrusted Header `file_size` & `ZIP_LZMA` / `ZIP_BZIP2`
- **Severity**: `L0 Blocker`
- **Anti-Pattern**: Validating uploaded `.docx`/`.xlsx`/`.pptx`/`.zip` files solely by summing `ZipInfo.file_size`.
- **Why It Happens**: Attackers spoof `file_size = 1` in the ZIP directory with `ZIP_LZMA`/`ZIP_BZIP2`; Python's `ZipExtFile._read1` decompresses without `max_length` before slicing, yielding ~20,000× RAM amplification (OOM from a tiny upload).
- **Safe Primitive**: Restrict Office archives to `ZIP_STORED` / `ZIP_DEFLATED` and enforce a streaming decompressed-byte cap while reading chunks; wrap broken media/relationship lookups (`KeyError`) per item.

### `PF-14` — Raw HTML / Remote-Media Exfiltration Bypassing Safe Markdown Rendering
- **Severity**: `L0 Blocker`
- **Anti-Pattern**: Routing chat answers through `renderSafeMarkdown()` while secondary UI surfaces (review cards, revision previews, reading overlays) call raw `MarkdownRenderer.render()`, or escaping `[` in generated Markdown while leaving raw HTML tags (`<img src="https://...">`, `<iframe>`, `<style>`) unescaped.
- **Safe Primitive**: Ban raw `MarkdownRenderer.render` / `innerHTML` via `TS-XSS-01` / `TS-XSS-02`; route every untrusted/LLM text render through the single sanitized detached-DOM renderer and escape raw HTML tags in neutralizers.
- **Mechanical Sensor**: `TS-XSS-01`, `TS-XSS-02`.

### `PF-15` — Shell String Concatenation (`cmd.exe /c`, `shell=True`) & Regex-Based Security Gates
- **Severity**: `L0 Blocker`
- **Anti-Pattern**: Embedding `subprocess.list2cmdline` inside `cmd.exe /d /s /c "..."` (unquoted `&`/`^`/`%` paths like `D:\R&D\app` become command injection!), using regexes instead of `ast.parse()` for static security gates, or validating sandboxed executables by `basename` / trusting `PYTHONPATH` tail entries / thread-local reentrancy windows.
- **Safe Primitive**: Never invoke shells (`shell=False`, pass env directly); use `ast.parse()` on full patched files for import/call security gates; verify executable `realpath` against read-only trusted directories.
- **Mechanical Sensor**: `PY-SEC-01`.

### `PF-16` — ReDoS Catastrophic Backtracking & Heuristic Security Guessing
- **Severity**: `L0 Blocker`
- **Anti-Pattern**: Hand-writing nested-quantifier regexes (e.g., `(\s+)+`, `([^<]+)+`, `(.*)+`) or "guessing" which lines are indented code blocks / safe HTML tags for cosmetic convenience.
- **Why It Happens**: Nested quantifiers freeze the UI/worker for minutes on ~300 crafted characters (ReDoS), and heuristic guesses around HTML/Markdown boundaries reliably open XSS or link-corruption holes.
- **Safe Primitive**: Use linear non-overlapping tokenizers or real parsers; NEVER guess security boundaries for cosmetic formatting; run a 300-character adversarial timing test (`<50ms`) on every parser/sanitizer.
- **Mechanical Sensor**: `PY-REGEX-01`, `TS-REGEX-01`, `test_parser_fuzz_invariants.py:assert_no_redos_freeze`.
