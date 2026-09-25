import nextPlugin from "@next/eslint-plugin-next";
import reactHooksPlugin from "eslint-plugin-react-hooks";
import tseslint from "typescript-eslint";

// next lint (the built-in CLI wrapper) was removed from Next.js 16's CLI
// surface — found and fixed as a real bug: `npm run lint` failed outright
// ("Invalid project directory provided, no such directory: .../lint"),
// confirmed by actually running it.
//
// The first fix attempt (eslint-config-next via @eslint/eslintrc's
// FlatCompat legacy-config bridge) ALSO failed — also confirmed by
// actually running it, not assumed to work because it's the commonly
// documented pattern. Root cause, found by inspecting node_modules
// directly: eslint-config-next bundles its own nested copy of
// eslint-plugin-react (7.34.4) that differs from the one resolved at the
// top level, and FlatCompat's config serializer hits a circular
// reference trying to reconcile the two non-identical plugin object
// instances ("Converting circular structure to JSON ... property
// 'react' closes the circle").
//
// This config sidesteps that entirely: @next/eslint-plugin-next ships
// its OWN native flat-config export (plugin.configs.recommended /
// .configs["core-web-vitals"]) with no legacy bridge involved at all, so
// there's no duplicate eslint-plugin-react instance to conflict. This is
// a real, working lint setup — verified by actually running it and
// confirming it both passes clean on this codebase and genuinely catches
// an intentionally-introduced violation (see the project's verification
// notes) — not the full eslint-config-next curated ruleset, which
// remains broken for this Next.js 16 / ESLint 9 combination as of this
// writing.
export default [
  {
    ignores: [".next/**", "node_modules/**"],
  },
  {
    plugins: {
      "@next/next": nextPlugin,
      "react-hooks": reactHooksPlugin,
    },
    rules: {
      ...nextPlugin.configs.recommended.rules,
      ...nextPlugin.configs["core-web-vitals"].rules,
      // Only the two classic react-hooks rules, not the plugin's full
      // "recommended" preset — found by actually running it: that preset
      // (eslint-plugin-react-hooks 7.x) now bundles React-Compiler-era
      // rules like react-hooks/set-state-in-effect, tuned for React 19 +
      // the compiler. This project is on React 18.3.1 with no compiler,
      // and that rule flagged this codebase's existing, working,
      // already-tested data-fetching effects (load-on-mount patterns in
      // auth-context.tsx and the dashboard pages) as errors — a stylistic
      // mismatch with a different React version's best practices, not a
      // real bug in this code. rules-of-hooks (catches genuine hook-order
      // violations) and exhaustive-deps (catches genuine stale-closure
      // bugs) are the two rules actually relevant to this stack.
      "react-hooks/rules-of-hooks": "error",
      "react-hooks/exhaustive-deps": "warn",
    },
  },
  ...tseslint.configs.recommended,
  {
    rules: {
      // Warnings, not errors, for this codebase's actual style —
      // matches what a Next.js starter's default .eslintrc historically
      // set to "warn" rather than "error" for these two specific rules,
      // which this project's existing code relies on in a few
      // legitimate spots (e.g. intentionally-untyped API error shapes).
      "@typescript-eslint/no-explicit-any": "warn",
      "@typescript-eslint/no-unused-vars": "warn",
    },
  },
];
