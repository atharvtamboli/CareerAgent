import parser from "@typescript-eslint/parser";
export default [{ignores:[".next/**","node_modules/**","**/*.d.ts","test-results/**"]},
{files:["**/*.ts","**/*.tsx","**/*.mjs"],languageOptions:{parser,parserOptions:{ecmaFeatures:{jsx:true}}},
rules:{"no-debugger":"error","no-unreachable":"error","no-duplicate-case":"error","no-constant-binary-expression":"error","no-empty":["error",{allowEmptyCatch:true}]}}];
