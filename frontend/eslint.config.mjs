import { FlatCompat } from "@eslint/eslintrc";

const compat = new FlatCompat({ baseDirectory: import.meta.dirname });

const config = [
  { ignores: [".next/**", "node_modules/**", "next-env.d.ts", "src/lib/api/schema.d.ts", "coverage/**"] },
  ...compat.extends("next/core-web-vitals", "next/typescript"),
  {
    // As fixtures de src/testes só servem aos testes (T-126): o app fala com a API real.
    files: ["src/**/*.{ts,tsx}"],
    ignores: ["src/testes/**", "src/**/*.test.{ts,tsx}"],
    rules: {
      "no-restricted-imports": ["error", { patterns: [{ group: ["@/testes/*", "**/testes/*"], message: "Fixtures de teste não entram no app." }] }],
    },
  },
  {
    // Site público da vitrine (T-483, ADR 0045, item 5): os textos da locadora saem como texto puro. Nada de HTML cru no grupo.
    files: ["src/app/(vitrine)/**/*.{ts,tsx}", "src/components/vitrine/**/*.{ts,tsx}", "src/lib/vitrine/**/*.{ts,tsx}"],
    rules: {
      "no-restricted-syntax": ["error", { selector: 'JSXAttribute[name.name="dangerouslySetInnerHTML"]', message: "Proibido no site da vitrine: os textos da locadora saem escapados (CA-483-07)." }],
    },
  },
];

export default config;
