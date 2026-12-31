#!/usr/bin/env node
/**
 * Actionable TypeScript / JavaScript structural invariant checker (zero npm dependencies).
 *
 * Every violation prints file:line, rule ID, reason, and exact remediation instructions
 * so coding agents can self-correct without human intervention.
 *
 * Escape hatch (explicitly audited):
 *   // harness-allow: <RULE_ID> -- <concrete reason>
 */
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const ALLOW_RE = /\/\/\s*harness-allow:\s*([A-Z0-9-]+)(?:\s+until:(\d{4}-\d{2}-\d{2}))?(?:\s+--\s+(.+))?$/;

function hasNestedQuantifier(pattern) {
  let inClass = false;
  let escaped = false;
  const stack = [];
  for (let i = 0; i < pattern.length; i++) {
    const ch = pattern[i];
    if (escaped) { escaped = false; continue; }
    if (ch === "\\") { escaped = true; continue; }
    if (inClass) { if (ch === "]") inClass = false; continue; }
    if (ch === "[") { inClass = true; continue; }
    if (ch === "(") { stack.push(false); continue; }
    if (ch === ")") {
      const innerQuant = stack.length > 0 ? stack.pop() : false;
      const nxt = pattern[i + 1] ?? "";
      const outerQuant =
        nxt === "+" ||
        nxt === "*" ||
        (nxt === "{" && /^\{\d*,?\d*\}/.test(pattern.slice(i + 1, i + 12)));
      if (innerQuant && outerQuant) return true;
      if ((innerQuant || outerQuant) && stack.length > 0) stack[stack.length - 1] = true;
      continue;
    }
    if ((ch === "+" || ch === "*") && stack.length > 0) {
      stack[stack.length - 1] = true;
    } else if (ch === "{" && stack.length > 0 && /^\{\d*,\d*\}/.test(pattern.slice(i, i + 12))) {
      stack[stack.length - 1] = true;
    }
  }
  return false;
}

function extractRegexPatterns(codeLine) {
  const found = [];
  // new RegExp("...") / new RegExp('...')
  for (const m of codeLine.matchAll(/\bnew\s+RegExp\s*\(\s*(['"])((?:\\.|(?!\1).)+)\1/g)) {
    found.push(m[2]);
  }
  // Literal /.../flags (conservative: preceded by =, (, [, :, ,, ?, !, return, or start)
  for (const m of codeLine.matchAll(/(?:^|[=(\[:,?!\s])\/((?:\\.|\[(?:\\.|[^\]])+\]|[^/\\\n])+)\/[gimsuydv]*/g)) {
    found.push(m[1]);
  }
  return found;
}

function globToRegex(glob) {
  const escaped = glob
    .replace(/[.+^${}()|[\]\\]/g, "\\$&")
    .replace(/\*\*/g, "__DOUBLE_STAR__")
    .replace(/\*/g, "[^/]*")
    .replace(/__DOUBLE_STAR__/g, ".*");
  return new RegExp(`(^|/)${escaped}$`);
}

function matchesAny(rel, patterns) {
  for (const pat of patterns || []) {
    if (globToRegex(pat).test(rel) || rel.endsWith(pat) || `/${rel}`.includes(`/${pat}`)) {
      return true;
    }
  }
  return false;
}

const SOURCE_FILE = /\.(ts|tsx|js|jsx|mjs|cjs)$/;

/** What git tracks or would add; outside a repository, everything on disk. */
function listFiles(dir) {
  const args = ["--literal-pathspecs", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", dir];
  const res = spawnSync("git", args, { encoding: "utf8", maxBuffer: 1 << 28 });
  if (res.status !== 0) return walkFiles(dir);
  const listed = [...new Set(res.stdout.split("\0").filter(Boolean))].map((rel) => path.resolve(rel));
  return listed.filter((full) => SOURCE_FILE.test(full) && fs.existsSync(full));
}

function walkFiles(dir, out = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (entry.name === "node_modules" || entry.name === ".git" || entry.name === "dist") continue;
      walkFiles(full, out);
    } else if (SOURCE_FILE.test(entry.name)) {
      out.push(full);
    }
  }
  return out;
}

const RAW_TIMER_RE =
  /(?:(?<![\w$.])(?<!\btypeof\s+)|\b(?:window|globalThis|global|self)\??\.)(?:setTimeout|setImmediate|requestAnimationFrame|requestIdleCallback)\s*(?:\?\.\s*)?\(|=\s*(?:\w+\.)?(?:setTimeout|setImmediate|requestAnimationFrame|requestIdleCallback)(?!\w)/;
const COMMENT_RE = /(?<!:)\/\/[^\n]*|\/\*[^]*?(?:\*\/|$(?![^]))/y;
const STRING_RE = /"(?:\\[^]|[^"\\\n])*"|'(?:\\[^]|[^'\\\n])*'|`(?:\\[^]|[^`\\])*`/y;
const REGEX_RE = /\/(?![*/])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\[\n])+\/[a-z]*/y;
const REGEX_BEFORE_RE = /(?:^|[=(,:[!&|?{;+*%~^-]|=>|\b(?:return|typeof|case|in|of))\s*$/;

function matchAt(re, src, i) {
  re.lastIndex = i;
  return re.exec(src)?.[0] ?? "";
}

/**
 * Split source into code lines without comments, plus the same lines with string and regex contents blanked.
 * Line numbers are preserved. Same lexing as check_comments_and_hygiene.py.
 */
function splitCode(src) {
  let code = "";
  let bare = "";
  let i = 0;
  while (i < src.length) {
    const ch = src[i];
    const comment = ch === "/" ? matchAt(COMMENT_RE, src, i) : "";
    if (comment) {
      const newlines = comment.replace(/[^\n]/g, "");
      code += newlines;
      bare += newlines;
      i += comment.length;
      continue;
    }
    let literal = "";
    if (ch === '"' || ch === "`" || (ch === "'" && !/[\p{L}\p{N}]/u.test(src[i - 1] ?? ""))) {
      literal = matchAt(STRING_RE, src, i);
    } else if (ch === "/" && REGEX_BEFORE_RE.test(src.slice(Math.max(0, i - 40), i))) {
      literal = matchAt(REGEX_RE, src, i);
    }
    code += literal || ch;
    bare += literal ? literal.replace(/[^\n]/g, " ") : ch;
    i += literal.length || 1;
  }
  // Importing a hook is judged where it is called, unless the import renames it out of sight.
  bare = bare.replace(/\bimport\b[^;()]*?\bfrom\b/g, (statement) =>
    statement.replace(/\w+Effect\b(?!\s+as\b)/g, (name) => " ".repeat(name.length)));
  return { codeLines: code.split(/\r?\n/), bareLines: bare.split(/\r?\n/) };
}

function allowStatus(rawLines, lineNumber, rule) {
  const raw = rawLines[lineNumber - 1] ?? "";
  const m = ALLOW_RE.exec(raw);
  if (!m || m[1] !== rule) return "none";
  return (m[3] ?? "").trim().length >= 5 ? "valid" : "missing_reason";
}

function checkFile(filePath, rel, cfg) {
  const src = fs.readFileSync(filePath, "utf8");
  const rawLines = src.split(/\r?\n/);
  const { codeLines, bareLines } = splitCode(src);
  const allowed = cfg.allowed_paths ?? {};
  const layerRules = cfg.forbidden_imports ?? [];
  const violations = [];

  const report = (line, rule, message, remediation) => {
    if (matchesAny(rel, allowed[rule])) return;
    const status = allowStatus(rawLines, line, rule);
    if (status === "valid") return;
    if (status === "missing_reason") {
      violations.push({
        path: rel,
        line,
        rule: `${rule}:BAD-ALLOW`,
        message: `\`// harness-allow: ${rule}\` requires a concrete reason (\`-- <reason>\`).`,
        remediation: `Use \`// harness-allow: ${rule} -- <why this line is safe>\` or fix the violation.`,
      });
      return;
    }
    violations.push({ path: rel, line, rule, message, remediation });
  };

  const hasClearInterval = /\bclearInterval\s*\(/.test(codeLines.join("\n"));

  for (let idx = 0; idx < codeLines.length; idx++) {
    const line = idx + 1;
    const code = codeLines[idx];
    if (!code.trim()) continue;

    // TS-XSS-01: Raw HTML / DOM injection sinks
    if (/\.(?:innerHTML|outerHTML)\s*=|\binsertAdjacentHTML\s*\(|\bdocument\.write\s*\(|\beval\s*\(|\bnew\s+Function\s*\(/.test(code)) {
      report(
        line,
        "TS-XSS-01",
        "Raw HTML/script sink risks XSS and remote-media exfiltration (INV-04).",
        "Use `textContent`, DOM builders, or `renderSafeMarkdown(...)` (see .harness/pitfalls/04-untrusted-input-xss-and-parsers.md PF-14).",
      );
    }

    // TS-XSS-02: Raw MarkdownRenderer.render bypassing sanitizer
    if (/\bMarkdownRenderer\.render(?:Markdown)?\s*\(/.test(code)) {
      report(
        line,
        "TS-XSS-02",
        "Direct `MarkdownRenderer.render*()` bypasses detached-DOM sanitization and remote-media stripping (INV-04).",
        "Route all markdown rendering through the single `renderSafeMarkdown(...)` helper.",
      );
    }

    // TS-STORE-01: Direct unserialized saveData
    if (/\.saveData\s*\(/.test(code)) {
      report(
        line,
        "TS-STORE-01",
        "Direct `.saveData()` outside the serialized store causes concurrent stale-snapshot clobbering (INV-01).",
        "Route all persistence through a single serialized `store.update(...)` queue (see PF-02).",
      );
    }

    // TS-UI-01: Raw global toast/notice outside guarded scope
    if (/\bewNotice\s*\(|\bnew\s+Notice\s*\(/.test(code)) {
      report(
        line,
        "TS-UI-01",
        "Raw global notice bypasses AccountScope/ViewScope disposal guards and leaks after account switch or unload (INV-06).",
        "Call `scope.notice(...)` bound to the active account/view lifecycle (see PF-19).",
      );
    }

    // TS-ASYNC-01: Untracked setInterval without matching clearInterval
    if (/(?:^|[^\w.])(?:window\.)?setInterval\s*\(/.test(code) && !hasClearInterval) {
      report(
        line,
        "TS-ASYNC-01",
        "`setInterval()` without a corresponding `clearInterval()` leaks timers on view close/dispose (INV-06).",
        "Register intervals via a disposable `scope.setInterval(...)` or explicitly clear them in `dispose()`/`onClose()`.",
      );
    }

    // TS-EFFECT-01: Raw effect hooks in product code
    if (/(?<!\w)use(?:Layout|Insertion)?Effect(?!\w)/.test(bareLines[idx])) {
      report(
        line,
        "TS-EFFECT-01",
        "`useEffect` in product code hides data flow and breeds loops, races and stale state.",
        "Compute it during render, do it in the event handler, reset with `key`, or load through the project's query library. Syncing with an outside system belongs in one named hook under `primitives/`.",
      );
    }

    // TS-TIMER-01: Raw timers used to paper over ordering bugs
    if (RAW_TIMER_RE.test(bareLines[idx]) || /["'](?:node:)?timers(?:\/promises)?["']/.test(code)) {
      report(
        line,
        "TS-TIMER-01",
        "A raw timer usually hides an ordering bug, and the next agent copies it.",
        "Fix the real cause: await the event or state you are waiting for. A genuine delay goes through `scope.setTimeout(...)` from `primitives/async-scope`, which also cleans up.",
      );
    }

    // TS-TYPE-01: Unvalidated JSON.parse(...) cast via `as`
    if (/\bJSON\.parse\s*\([^)]*\)\s+as\b/.test(code)) {
      report(
        line,
        "TS-TYPE-01",
        "Casting raw `JSON.parse(...) as T` bypasses boundary validation and hides runtime crashes.",
        "Assign `const raw: unknown = JSON.parse(...)` and validate with a boundary schema/type guard (see .harness/principles.md).",
      );
    }

    // TS-LOG-01: Raw console.log left in shipped TS code
    if (/\bconsole\.log\s*\(/.test(code)) {
      report(
        line,
        "TS-LOG-01",
        "Raw `console.log()` pollutes production stdout and lacks structured diagnostic context.",
        "Use the project's structured logger or remove debug logging before committing.",
      );
    }

    // TS-REGEX-01: Nested-quantifier ReDoS regex bomb
    for (const pat of extractRegexPatterns(code)) {
      if (hasNestedQuantifier(pat)) {
        report(
          line,
          "TS-REGEX-01",
          `Nested-quantifier regex \`/${pat.slice(0, 60)}/\` risks catastrophic backtracking (ReDoS) and UI freezes.`,
          "Rewrite with linear non-overlapping character classes or a real parser, and add a 300-char hostile timing test (<50ms).",
        );
        break;
      }
    }

    // TS-LAYER-01: Forbidden cross-layer imports
    const importMatch = /\b(?:import|export)\b[^'"]*['"]([^'"]+)['"]|\brequire\s*\(\s*['"]([^'"]+)['"]\s*\)/.exec(code);
    if (importMatch) {
      const target = importMatch[1] || importMatch[2] || "";
      for (const lr of layerRules) {
        if (matchesAny(rel, [lr.from_glob])) {
          for (const banned of lr.ban_substrings || []) {
            if (target.includes(banned)) {
              report(
                line,
                "TS-LAYER-01",
                `Forbidden cross-layer import \`${target}\` in \`${rel}\`.`,
                lr.remediation || "Respect the layer DAG in .harness/boundaries.md.",
              );
            }
          }
        }
      }
    }
  }

  return violations;
}

function parseArgs(argv) {
  const out = { config: "harness/config.json", roots: null };
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === "--config" && argv[i + 1]) {
      out.config = argv[++i];
    } else if (argv[i] === "--roots") {
      out.roots = [];
      while (i + 1 < argv.length && !argv[i + 1].startsWith("--")) {
        out.roots.push(argv[++i]);
      }
    }
  }
  return out;
}

function main() {
  const args = parseArgs(process.argv.slice(2));
  const cwd = process.cwd();
  const cfgPath = path.resolve(cwd, args.config);
  const cfg = fs.existsSync(cfgPath) ? (JSON.parse(fs.readFileSync(cfgPath, "utf8")).typescript ?? {}) : {};
  const roots = args.roots ?? cfg.roots ?? ["frontend/src", "web/src", "obsidian-plugin/src", "packages"];
  const ignore = cfg.ignore_globs ?? [];

  const files = [];
  for (const r of roots) {
    const full = path.resolve(cwd, r);
    if (!fs.existsSync(full)) continue;
    const stat = fs.statSync(full);
    const candidates = stat.isDirectory() ? listFiles(full) : [full];
    for (const f of candidates) {
      const rel = path.relative(cwd, f).split(path.sep).join("/");
      if (!matchesAny(rel, ignore)) files.push({ full: f, rel });
    }
  }

  const all = [];
  for (const { full, rel } of files) {
    all.push(...checkFile(full, rel, cfg));
  }

  if (all.length > 0) {
    console.log(`FAIL [ts-invariants]: ${all.length} violation(s) across ${files.length} file(s):\n`);
    for (const v of all) {
      console.log(`  ${v.path}:${v.line} [${v.rule}] ${v.message}`);
      console.log(`    -> Remediation: ${v.remediation}\n`);
    }
    process.exit(1);
  }

  console.log(`OK [ts-invariants]: 0 violations (${files.length} TS/JS file(s) scanned).`);
}

main();
