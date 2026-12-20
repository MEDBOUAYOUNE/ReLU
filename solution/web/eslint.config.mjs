import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

const eslintConfig = defineConfig([
  ...nextVitals,
  ...nextTs,
  // Colours come from app/styles/tokens.css: no hex value in a component.
  {
    files: ["components/**/*.{ts,tsx}"],
    rules: {
      "no-restricted-syntax": ["error", ...["Literal[value=/HEX/]", "TemplateElement[value.raw=/HEX/]", "JSXText[value=/HEX/]"].map((s) => ({
        selector: s.replace("HEX", "#([0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})\\b"),
        message: "Use a token from app/styles/tokens.css instead of a hex colour.",
      }))],
    },
  },
  // Texts come from lib/i18n.ts.
  {
    files: ["components/chat/**/*.tsx"],
    rules: { "react/jsx-no-literals": ["error", { allowedStrings: ["[", "]", ":"] }] },
  },
  // Override default ignores of eslint-config-next.
  globalIgnores([
    // Default ignores of eslint-config-next:
    ".next/**",
    "out/**",
    "build/**",
    "next-env.d.ts",
  ]),
]);

export default eslintConfig;
