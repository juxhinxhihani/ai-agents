# React standards (stack-react)
- TypeScript strict; no `any` without a comment; feature folders; shared UI in `src/shared/ui`.
- Server state with TanStack Query, forms with react-hook-form + zod, every screen handles loading, empty and error states.
- Accessibility: semantic HTML, labels, focus management, contrast AA, keyboard paths; check with axe in tests.
- Tests: Vitest + Testing Library (behavior, not implementation), MSW for HTTP, Playwright for key flows with screenshots in light/dark and mobile/desktop.
- Design: follow DESIGN.md and the design-taste-frontend / high-end-visual-design skills; UI changes need the frontend-playwright-testing skill.
