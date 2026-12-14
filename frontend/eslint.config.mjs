import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

export default defineConfig([
  globalIgnores([".next/**", ".pages/**", "node_modules/**", "**/*.d.ts", "test-results/**"]),
  ...nextVitals,
  ...nextTs,
  {
    // Next and PostCSS read these as plain config objects; a named binding adds nothing.
    files: ["*.config.mjs"],
    rules: { "import/no-anonymous-default-export": "off" },
  },
  {
    files: ["**/*.ts", "**/*.tsx", "**/*.mjs"],
    rules: {
      "no-debugger": "error",
      "no-unreachable": "error",
      "no-duplicate-case": "error",
      "no-constant-binary-expression": "error",
      "no-empty": ["error", { allowEmptyCatch: true }],
    },
  },
]);
