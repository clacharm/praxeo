import js from "@eslint/js";
import jsxA11y from "eslint-plugin-jsx-a11y";
import reactHooks from "eslint-plugin-react-hooks";
import reactRefresh from "eslint-plugin-react-refresh";
import globals from "globals";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["dist", "src/lib/api/generated"] },
  {
    files: ["**/*.{ts,tsx}"],
    extends: [js.configs.recommended, ...tseslint.configs.recommended, jsxA11y.flatConfigs.recommended],
    languageOptions: { ecmaVersion: 2023, globals: globals.browser },
    plugins: { "react-hooks": reactHooks, "react-refresh": reactRefresh },
    rules: {
      ...reactHooks.configs.recommended.rules,
      "react-refresh/only-export-components": ["warn", { allowConstantExport: true }],
      // Tout appel HTTP passe par le client généré (src/lib/api) ou src/lib/http.ts.
      "no-restricted-globals": ["error", { name: "fetch", message: "Utiliser le client API généré (src/lib/api)." }],
      "no-restricted-imports": [
        "error",
        { paths: [{ name: "axios", message: "Importer src/lib/http.ts, pas axios directement." }] },
      ],
    },
  },
  {
    // Le client HTTP lui-même et les aides de test (erreurs simulées).
    files: ["src/lib/http.ts", "src/lib/http.test.ts", "src/test/**"],
    rules: { "no-restricted-imports": "off" },
  },
  {
    // Modules de configuration (routes, aides de test) : pas des composants à recharger à chaud.
    files: ["src/router.tsx", "src/test/**"],
    rules: { "react-refresh/only-export-components": "off" },
  },
);
