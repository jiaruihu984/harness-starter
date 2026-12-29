#!/usr/bin/env node
/**
 * Claude Code PreToolUse guard: refuses irreversible git/file commands and reads of `.env` secrets.
 * Wired in `.claude/settings.json`. Exit 2 blocks the tool call and shows stderr to the agent.
 *
 * This stops mistakes, not a determined attacker: a script file, a variable holding a path, or a
 * recursive grep can still reach the same effect. `.githooks/pre-push` independently refuses
 * history rewrites, whichever tool runs git.
 */
import fs from "node:fs";
import { fileURLToPath } from "node:url";

const SECRET_NAME = /^\.env(\..+)?$/i;
const TEMPLATE_NAME = /\.(example|sample|template|dist)$/i;
const SHELLS = new Set(["bash", "sh", "zsh", "dash", "ksh", "pwsh", "powershell", "cmd"]);
const INTERPRETERS = /^(python[\d.]*|node|ruby|perl|php|deno|bun)$/;
const WRAPPERS = new Set([
  "sudo", "env", "command", "nohup", "time", "exec", "builtin", "timeout", "nice", "xargs",
  "if", "then", "elif", "else", "while", "until", "do", "!", "{",
]);
const PATTERN_FIRST = new Set(["grep", "egrep", "fgrep", "rg", "ag", "sed", "awk"]);
const NAME_ONLY = new Set(["ls", "stat", "test", "[", "[[", "touch", "echo", "printf", "chmod", "test-path", "new-item"]);
const COPIERS = new Set(["cp", "mv", "install", "ln", "copy-item", "move-item", "copy", "move"]);
const REMOVERS = new Set(["rm", "remove-item", "ri", "rd", "rmdir", "del"]);
const ROOT_TARGET = /^(\/|\/\*|~|~\/|~\/\*|\$\{?HOME\}?\/?\*?|\.|\.\/|\.\/\*|\.\.|\.\.\/|\*|(\.[\\/])?\.git[\\/]?|[a-z]:[\\/]?\*?)$/i;

const OWNER_RUNS_IT = "If it is really needed, explain why and ask the owner to run it in their own terminal.";
const SECRET_REASON =
  "touches a real `.env` file, which holds secrets. Read `.env.example` for variable names, pass `--env-file` to run the app, and ask the owner to fill in values.";

function isSecretPath(word) {
  return word.split(/[\\/:=@,]/).some((part) => {
    if (TEMPLATE_NAME.test(part)) return false;
    if (SECRET_NAME.test(part)) return true;
    if (!/^\.e?.*[*?[]/.test(part)) return false;
    const glob = part.replace(/[.+^${}()|\\]/g, "\\$&").replace(/\*/g, ".*").replace(/\?/g, ".");
    try {
      return new RegExp(`^${glob}$`, "i").test(".env");
    } catch {
      return false;
    }
  });
}

/** Return the index just past the `)` that closes the `$(` whose body starts at `start`. */
function closeParen(src, start) {
  let depth = 1;
  let quote = "";
  for (let i = start; i < src.length; i++) {
    const ch = src[i];
    if (ch === "\\" && quote !== "'") i++;
    else if (quote) quote = ch === quote ? "" : quote;
    else if (ch === "'" || ch === '"') quote = ch;
    else if (ch === "(") depth++;
    else if (ch === ")" && --depth === 0) return i + 1;
  }
  return src.length + 1;
}

/** Split shell source into simple commands; command substitutions are returned as nested scripts. */
function parseShell(src, isPowerShell) {
  const escape = isPowerShell ? "`" : "\\";
  const commands = [];
  const nested = [];
  let command = { words: [], stdin: [], heredoc: "" };
  let word = null;
  let redirect = "";
  let pendingHeredocs = [];
  let i = 0;

  const endWord = () => {
    if (word === null) return;
    if (redirect === "<<") pendingHeredocs.push({ delimiter: word, owner: command });
    else if (redirect === "<") command.stdin.push(word);
    else if (!redirect) command.words.push(word);
    word = null;
    redirect = "";
  };
  const endCommand = () => {
    endWord();
    if (command.words.length || command.stdin.length) commands.push(command);
    command = { words: [], stdin: [], heredoc: "" };
  };
  const substitution = () => {
    if (src.startsWith("$(", i)) {
      const end = closeParen(src, i + 2);
      nested.push(src.slice(i + 2, end - 1));
      i = end;
    } else {
      const close = src.indexOf("`", i + 1);
      const end = close === -1 ? src.length : close;
      nested.push(src.slice(i + 1, end));
      i = end + 1;
    }
    word = `${word ?? ""}$()`;
  };
  const startsSubstitution = () => src.startsWith("$(", i) || (!isPowerShell && src[i] === "`");
  const readHeredocs = () => {
    for (const { delimiter, owner } of pendingHeredocs) {
      while (i < src.length) {
        const eol = src.indexOf("\n", i);
        const line = src.slice(i, eol === -1 ? src.length : eol);
        i = eol === -1 ? src.length : eol + 1;
        if (line.trim() === delimiter) break;
        owner.heredoc += `${line}\n`;
      }
    }
    pendingHeredocs = [];
  };

  while (i < src.length) {
    const ch = src[i];
    if (ch === escape) {
      if (src[i + 1] !== "\n") word = (word ?? "") + (src[i + 1] ?? "");
      i += 2;
    } else if (ch === "'") {
      const close = src.indexOf("'", i + 1);
      const end = close === -1 ? src.length : close;
      word = (word ?? "") + src.slice(i + 1, end);
      i = end + 1;
    } else if (ch === '"') {
      word ??= "";
      i++;
      while (i < src.length && src[i] !== '"') {
        if (src[i] === escape) {
          word += src[i + 1] ?? "";
          i += 2;
        } else if (startsSubstitution()) substitution();
        else word += src[i++];
      }
      i++;
    } else if (startsSubstitution()) {
      substitution();
    } else if (ch === "#" && word === null) {
      while (i < src.length && src[i] !== "\n") i++;
    } else if (ch === "\n") {
      endCommand();
      i++;
      readHeredocs();
    } else if (ch === " " || ch === "\t" || ch === "\r") {
      endWord();
      i++;
    } else if (ch === "<" || ch === ">") {
      if (/^\d+$/.test(word ?? "")) word = null;
      endWord();
      const operator = /^(<<<|<<-?|<|>>|>&|>\||>)/.exec(src.slice(i))[0];
      redirect = operator === "<<<" ? ">" : operator.startsWith("<<") ? "<<" : operator[0];
      i += operator.length;
    } else if (ch === "&" && src[i + 1] === ">") {
      i++;
    } else if (";|&()".includes(ch)) {
      endCommand();
      i++;
    } else {
      word = (word ?? "") + ch;
      i++;
    }
  }
  endCommand();
  return { commands, nested };
}

const programName = (word = "") => word.split(/[\\/]/).pop().toLowerCase().replace(/\.exe$/, "");

/** Drop `FOO=1`, `sudo -u x`, `timeout 30`, `xargs -n 1`, `if`, ... to reach the program that runs. */
function unwrap(words) {
  let i = 0;
  while (i < words.length) {
    if (/^\w+=/.test(words[i])) i++;
    else if (WRAPPERS.has(programName(words[i]))) {
      i++;
      while (i < words.length && /^(-.*|\d+[smhd]?|\{\})$/.test(words[i])) i++;
    } else break;
  }
  return words.slice(i);
}

/** Expand `-uf` into letters, stopping at a letter that takes a value (`-m msg`). */
function shortFlags(args, valueLetters = "") {
  const flags = new Set();
  for (const arg of args) {
    if (!/^-[A-Za-z]/.test(arg)) continue;
    for (const letter of arg.slice(1)) {
      flags.add(letter);
      if (valueLetters.includes(letter)) break;
    }
  }
  return flags;
}

function gitDanger(words) {
  let i = 1;
  const isForeignHooksPath = (value) => /^core\.hookspath=/i.test(value) && !/=\.githooks\/?$/i.test(value);
  while (i < words.length && words[i].startsWith("-")) {
    if (words[i] === "-c" && isForeignHooksPath(words[i + 1] ?? "")) return "`git -c core.hooksPath` turns off the safety gates.";
    i += ["-C", "-c", "--git-dir", "--work-tree", "--namespace"].includes(words[i]) ? 2 : 1;
  }
  const sub = words[i];
  const args = words.slice(i + 1);
  const has = (...names) => args.some((arg) => names.includes(arg));
  const matches = (pattern) => args.some((arg) => pattern.test(arg));
  const wholeTree = has(".", "./", ":/", "*");

  switch (sub) {
    case "push": {
      const flags = shortFlags(args, "o");
      if (matches(/^--force(?!-if)/) || flags.has("f") || has("--mirror") || matches(/^\+/))
        return "`git push --force` rewrites remote history and can destroy commits. Merge the remote branch and push normally.";
      if (has("--delete", "--prune") || flags.has("d") || matches(/^:./)) return "This `git push` deletes remote branches or tags.";
      if (has("--no-verify")) return "`git push --no-verify` skips the pre-push gate. Fix what the gate reports.";
      return null;
    }
    case "reset":
      return matches(/^--ha(r|rd)?$/)
        ? "`git reset --hard` permanently discards uncommitted work. Use `git stash`, or `git reset --soft`/`--keep`."
        : null;
    case "clean": {
      const flags = shortFlags(args, "e");
      return (has("--force") || flags.has("f")) && !flags.has("n") && !has("--dry-run")
        ? "`git clean -f` permanently deletes untracked files. Preview with `git clean -n` and delete named files instead."
        : null;
    }
    case "checkout":
      return wholeTree || has("--force") || shortFlags(args, "bB").has("f")
        ? "This `git checkout` discards all uncommitted work. Use `git stash`, or name the exact file."
        : null;
    case "restore":
      return wholeTree && !(has("--staged", "-S") && !has("--worktree", "-W"))
        ? "`git restore .` discards all uncommitted work. Use `git stash`, or name the exact file."
        : null;
    case "branch": {
      const flags = shortFlags(args, "u");
      return flags.has("D") || ((flags.has("d") || has("--delete")) && (flags.has("f") || has("--force")))
        ? "`git branch -D` can delete unmerged commits. Use `git branch -d`, which refuses to lose work."
        : null;
    }
    case "stash":
      return ["clear", "drop"].includes(args[0]) ? "`git stash clear`/`drop` permanently deletes stashed work." : null;
    case "commit":
      return has("--no-verify") || shortFlags(args, "mFCctSu").has("n")
        ? "`git commit --no-verify` skips the pre-commit gate. Fix what the gate reports."
        : null;
    case "config": {
      const at = args.findIndex((arg) => /^core\.hookspath$/i.test(arg));
      const value = args[at + 1];
      return at !== -1 && (matches(/^--unset/) || has("unset") || (value && !/^\.githooks\/?$/.test(value)))
        ? "Changing `core.hooksPath` turns off the safety gates."
        : null;
    }
    default:
      return null;
  }
}

function readsSecret(name, words, stdin) {
  if (stdin.some(isSecretPath)) return true;
  if (NAME_ONLY.has(name)) return false;
  let args = words.slice(1);
  if (name === "git" && ["check-ignore", "ls-files", "status", "commit"].includes(args[0])) return false;
  if (name === "git" && args[0] === "rm" && args.includes("--cached")) return false;
  if (name === "find") return args.some(isSecretPath) && args.some((arg) => /^-(exec|execdir|ok|delete)$/.test(arg));
  if (COPIERS.has(name)) args = args.slice(0, -1);
  if (PATTERN_FIRST.has(name) && !args.some((arg) => /^(-e|-f|--regexp|--file)/.test(arg))) {
    const pattern = args.findIndex((arg) => !arg.startsWith("-"));
    // `sed -n 1p .env`: only the script/pattern itself is exempt.
    args = args.filter((_, index) => index !== pattern);
  }
  return args.some((arg, index) => !/^--env-file/.test(arg) && !/^--env-file$/.test(args[index - 1] ?? "") && isSecretPath(arg));
}

function scriptDanger(src, isPowerShell, depth = 0) {
  if (depth > 5) return "This command is nested too deeply to check.";
  const { commands, nested } = parseShell(src, isPowerShell);
  for (const script of nested) {
    const danger = scriptDanger(script, isPowerShell, depth + 1);
    if (danger) return danger;
  }
  for (const { words: rawWords, stdin, heredoc } of commands) {
    if (rawWords.some((word) => /^HARNESS_ALLOW_FORCE_PUSH=/.test(word)))
      return "`HARNESS_ALLOW_FORCE_PUSH` is the owner's override, not the agent's.";
    const words = unwrap(rawWords);
    const name = programName(words[0]);
    const args = words.slice(1);

    if (SHELLS.has(name) || name === "eval") {
      const at = args.findIndex((arg) => /^(-\w*c|-command|\/c)$/i.test(arg));
      const inner = name === "eval" ? args.join(" ") : at === -1 ? heredoc : args.slice(at + 1).join(" ");
      const danger = scriptDanger(inner, /^(pwsh|powershell)$/.test(name), depth + 1);
      if (danger) return danger;
    }
    if (name === "git") {
      const danger = gitDanger(words);
      if (danger) return danger;
    }
    if (REMOVERS.has(name)) {
      const recursive = args.some((arg) => /^(-[a-z]*r[a-z]*|--recursive|\/s)$/i.test(arg));
      if (recursive && args.some((arg) => ROOT_TARGET.test(arg)))
        return "This recursive delete targets a whole root, home, project, or `.git` directory. Name the exact subdirectory.";
    }
    if (INTERPRETERS.test(name) && args.some((arg) => /\b(open|read\w*|load\w*)\b/i.test(arg) && /(^|[^\w.])\.env(?!\.(example|sample|template|dist))\b/i.test(arg)))
      return `This command ${SECRET_REASON}`;
    if (readsSecret(name, words, stdin)) return `This command ${SECRET_REASON}`;
  }
  return null;
}

/** Return the reason a tool call must be blocked, or null when it may proceed. */
export function findDanger({ tool_name: tool, tool_input: input }) {
  if (tool === "Bash" || tool === "PowerShell") return scriptDanger(input.command, tool === "PowerShell");
  const paths = [input.file_path, input.path, input.glob].filter((value) => typeof value === "string");
  return paths.some(isSecretPath) ? `This ${tool} call ${SECRET_REASON}` : null;
}

function main() {
  let danger;
  try {
    danger = findDanger(JSON.parse(fs.readFileSync(0, "utf8")));
  } catch (error) {
    danger = `The guard could not check this call (${error.message}).`;
  }
  if (!danger) return;
  console.error(`BLOCKED [danger-guard]: ${danger}\nDo not work around this block. ${OWNER_RUNS_IT}`);
  process.exitCode = 2;
}

if (process.argv[1] && fs.realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) main();
