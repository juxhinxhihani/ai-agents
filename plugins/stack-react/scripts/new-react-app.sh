#!/usr/bin/env bash
# Scaffold a Vite + React + TypeScript app with strict TS, ESLint (type-aware, hooks, a11y), Prettier and Vitest.
# Usage: new-react-app.sh <name>
set -euo pipefail
NAME="${1:?usage: new-react-app.sh <name>}"
[[ "$NAME" =~ ^[a-z0-9][a-z0-9-]*$ ]] || { echo "name must be lowercase kebab-case" >&2; exit 1; }
HERE="$(cd "$(dirname "$0")/.." && pwd)"
CREATE_VITE="create-vite@9.2.1"
command -v npm >/dev/null || { echo "Node.js/npm not found" >&2; exit 1; }
[ -e "$NAME" ] && { echo "$NAME already exists" >&2; exit 1; }

npx --yes "$CREATE_VITE" "$NAME" --template react-ts --eslint --no-interactive --no-immediate
cd "$NAME"
cp "$HERE/templates/eslint.config.js" eslint.config.js
cp "$HERE/templates/prettierrc.json" .prettierrc.json
cp "$HERE/templates/vitest.config.ts" vitest.config.ts
mkdir -p src/test && cp "$HERE/templates/setup.ts" src/test/setup.ts && cp "$HERE/templates/App.test.tsx" src/test/App.test.tsx

node - <<'JS'
const fs = require('fs')
const strip = (s) => s.replace(/\/\*[\s\S]*?\*\//g, '').replace(/^\s*\/\/.*$/gm, '').replace(/,(\s*[}\]])/g, '$1')
for (const file of ['tsconfig.app.json', 'tsconfig.node.json']) {
  if (!fs.existsSync(file)) continue
  const cfg = JSON.parse(strip(fs.readFileSync(file, 'utf8')))
  Object.assign(cfg.compilerOptions, { strict: true, noUncheckedIndexedAccess: true, noImplicitOverride: true, noFallthroughCasesInSwitch: true })
  if (file === 'tsconfig.node.json') cfg.include = [...new Set([...(cfg.include || []), 'vitest.config.ts'])]
  if (file === 'tsconfig.app.json') cfg.compilerOptions.types = [...new Set([...(cfg.compilerOptions.types || []), 'vitest/globals', '@testing-library/jest-dom'])]
  fs.writeFileSync(file, JSON.stringify(cfg, null, 2) + '\n')
}
const pkg = JSON.parse(fs.readFileSync('package.json', 'utf8'))
Object.assign(pkg.scripts, { typecheck: 'tsc -b --noEmit', test: 'vitest', format: 'prettier --write .', 'format:check': 'prettier --check .' })
fs.writeFileSync('package.json', JSON.stringify(pkg, null, 2) + '\n')
// No non-null assertion on the root element (strict lint).
const main = fs.readFileSync('src/main.tsx', 'utf8').replace(
  "createRoot(document.getElementById('root')!).render(",
  "const rootElement = document.getElementById('root')\nif (!rootElement) throw new Error('Missing #root element')\n\ncreateRoot(rootElement).render(",
)
fs.writeFileSync('src/main.tsx', main)
JS

npm install --no-fund --no-audit
npm install --no-fund --no-audit -D vitest @vitest/coverage-v8 jsdom @testing-library/react @testing-library/dom @testing-library/user-event @testing-library/jest-dom eslint-plugin-jsx-a11y prettier
npx prettier --write . >/dev/null
npm run lint
npm run typecheck
npm test -- --run
npm run build
echo "Created $NAME in $(pwd)"
