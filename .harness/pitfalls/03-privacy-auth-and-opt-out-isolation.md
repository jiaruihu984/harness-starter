# Pitfalls 03 — Privacy, Auth & Opt-Out Isolation (`INV-03`)

> Read before adding or modifying any HTTP endpoint, SSE stream, export job, background miner, or deletion/forget pipeline.

### `PF-09` — Opt-In Privacy / Forget Checks & Split-Connection TOCTOU Leaks
- **Severity**: `L0 Blocker`
- **Anti-Pattern**: Relying on each route author to remember `if paused(conn, uid): ...`, OR reading business rows on Conn #1 and checking `paused` / `hidden_of` on Conn #2 afterward.
- **Why It Happens**: Every newly added read endpoint, SSE resume endpoint, badge/summary endpoint, or background miner forgets the check; a post-read check on Conn #2 leaks pre-forget data if the forget transaction commits between Conn #1 and Conn #2.
- **Safe Primitive**: Default-deny route policy enforced by a route-inventory contract test; read visibility state (`hidden_of` / `paused`) and business rows in ONE `REPEATABLE READ READ ONLY` snapshot (never nesting silently inside a `READ COMMITTED` transaction).
- **Mechanical Sensor**: `harness/checks/test_templates/test_route_policy_matrix.py`.
- **Horizontal Grep**: `rg '@router\.(get|post|put|patch|delete)\(' src/`

### `PF-10` — Broken Provenance Graph Direction & Incomplete Masking
- **Severity**: `L0 Blocker`
- **Anti-Pattern**: Passing a leaf node ID (`ep:`) instead of the root provenance node (`turn:`) into a forward BFS closure; masking display fields (`user_text`, `answer`) while leaving cached replay blobs (`prefix_messages`, `attachments`, DBOS event streams, `recap`, `undone` drafts) unmasked; calling a masker that ignores the entry's `type` (`proposal`) or needs preceding context (`user` `message_id`).
- **Safe Primitive**: Always test end-to-end provenance reachability from user action → downstream runs/signals/exports/LLM replay context, including **undo-then-re-check** (ensure suppressing & undoing never permanently drops records into a 7-day orphan cache or resurrects rows covered by an earlier active forget).

### `PF-11` — Missing Local/Admin Auth & Saved-Key Exfiltration on Server URL Change
- **Severity**: `L0 Blocker`
- **Anti-Pattern**: Letting any authenticated user mutate global `.env` / `os.environ` provider keys or trigger global network probes (`remove: true`, `?probe=true`); allowing `base_url` to change without re-entering `api_key` (sending stored credentials to an attacker server) or without blocking cloud metadata / link-local SSRF targets (`169.254.169.254`, `fe80::/10`, `port == 0`, `..` path traversal).
- **Safe Primitive**: Enforce local/admin guard on global configuration routes, compare canonicalized `(scheme, host, port, normpath, query, fragment)` before reusing any stored credential, and block link-local/metadata IPs in both HTTP routes and CLI setup scripts.
