// Strict Flat ESLint config for path-isolated, agent-safe TypeScript repos (@poteto / harness-starter)
// Install in your TS project: npm i -D eslint typescript-eslint
// Copy to repo root as `eslint.config.mjs`.

import tseslint from "typescript-eslint";

export default tseslint.config(
  {
    ignores: ["**/dist/**", "**/build/**", "**/node_modules/**", "**/*.js", "**/*.mjs"],
  },
  ...tseslint.configs.strictTypeChecked,
  {
    languageOptions: {
      parserOptions: {
        projectService: true,
      },
    },
    rules: {
      "@typescript-eslint/no-explicit-any": "error",
      "@typescript-eslint/no-floating-promises": "error",
      "@typescript-eslint/no-misused-promises": "error",
      "@typescript-eslint/switch-exhaustiveness-check": "error",
      "@typescript-eslint/consistent-type-imports": ["error", { prefer: "type-imports" }],
      "@typescript-eslint/no-non-null-assertion": "error",
      "no-console": "error",
      "no-restricted-syntax": [
        "error",
        {
          selector: "AssignmentExpression[left.property.name='innerHTML']",
          message: "Raw innerHTML assignment is banned (TS-XSS-01). Route HTML through primitives/safe-markdown.ts or use textContent.",
        },
        {
          selector: "AssignmentExpression[left.property.name='outerHTML']",
          message: "Raw outerHTML assignment is banned (TS-XSS-01). Use DOM builders or primitives/safe-markdown.ts.",
        },
        {
          selector: "CallExpression[callee.name='eval']",
          message: "eval() is banned (TS-XSS-01).",
        },
        {
          selector: "NewExpression[callee.name='Function']",
          message: "new Function() is banned (TS-XSS-01).",
        },
        {
          selector: "CallExpression[callee.name=/^use(Layout|Insertion)?Effect$/], CallExpression[callee.property.name=/^use(Layout|Insertion)?Effect$/]",
          message: "useEffect is banned in product code (TS-EFFECT-01). Compute during render, use the event handler, or a named hook in primitives/.",
        },
        {
          selector: "CallExpression[callee.name=/^(setTimeout|setImmediate|requestAnimationFrame|requestIdleCallback)$/]",
          message: "Raw timers are banned (TS-TIMER-01). Fix the ordering, or use scope.setTimeout from primitives/async-scope.",
        },
      ],
      "no-restricted-imports": [
        "error",
        {
          patterns: [
            {
              group: ["**/features/*/internal/**", "**/modules/*/_internal/**"],
              message: "Cross-feature internal import is banned (ARCH-INTERNAL-01). Import from the feature's `public.ts` boundary instead.",
            },
          ],
        },
      ],
    },
  },
  {
    // Client / renderer paths cannot import server modules or Node privileged I/O
    files: ["**/*.client.ts", "**/*.client.tsx", "**/client/**", "**/renderer/**", "**/ui/**"],
    rules: {
      "no-restricted-imports": [
        "error",
        {
          patterns: [
            {
              group: ["**/*.server", "**/*.server.*", "**/server/**", "**/main-process/**", "**/store/**", "node:*"],
              message: "Client/renderer code cannot import server, store, or Node I/O modules (ARCH-BOUNDARY-01). Share types via `contracts/`.",
            },
          ],
        },
      ],
    },
  },
  {
    // Pure logic & contracts cannot import I/O, store, UI, or entrypoints
    files: ["**/*.pure.ts", "**/contracts/**", "**/domain/**"],
    rules: {
      "no-restricted-imports": [
        "error",
        {
          patterns: [
            {
              group: ["node:*", "**/store/**", "**/entrypoints/**", "**/ui/**", "react-dom"],
              message: "Pure/domain/contracts modules must stay side-effect free (ARCH-PURE-01).",
            },
          ],
        },
      ],
    },
  },
  {
    // Only primitives/ may touch raw audited sinks
    files: ["**/primitives/**"],
    rules: {
      "no-restricted-syntax": "off",
      "no-console": "off",
    },
  },
);
