# Full-Stack AI Engineering Toolbox (Oct 2026)

What developers on Reddit, DEV, GitHub and tool review sites keep recommending for Claude Code and Codex.
★ = core (install first) · ◆ = recommended · ○ = optional / depends on stack

## 1. Reading tech docs during implementation
| Tool | Type | Why |
|------|------|-----|
| ★ **Context7** (`@upstash/context7-mcp`) | MCP | Gives the agent current docs for a specific library version. The most-recommended MCP on almost every 2026 list |
| ◆ Official framework MCPs/skills (e.g. Next.js, Angular, Microsoft Learn MCP, AWS docs MCP) | MCP | Docs straight from the vendor |
| ◆ `engineering:documentation` / docs skills | Skill | Writes READMEs, runbooks, API docs |

## 2. Code review
| Tool | Type | Why |
|------|------|-----|
| ★ **code-review** plugin (official Anthropic marketplace) | Claude plugin | Several review agents check the diff in parallel and score findings by confidence |
| ★ `/review` and `/security-review` | Built in (Claude Code) | Fast review of local changes |
| ◆ **pr-review-toolkit**, **security-guidance** | Claude plugins | Specialist reviewers (tests, types, silent failures); security warnings while editing |
| ★ Codex `/review` | Built in (Codex) | Reviews uncommitted changes or a branch against base |
| ◆ CodeRabbit / GitHub Copilot review | SaaS PR bot | Second opinion on every PR |
| ◆ **GitHub MCP** | MCP | Lets the agent read PRs, comments, Actions logs and post reviews |

## 3. Code scanning (SAST, secrets, dependencies, IaC)
| Tool | Type | Why |
|------|------|-----|
| ★ **Semgrep** (CLI + `semgrep mcp`) | SAST + MCP | Fast, free OWASP rule packs, SARIF output |
| ★ **gitleaks** | Secrets | Standard choice for scanning staged changes before commit |
| ★ **Trivy** | Deps + IaC + secrets + SBOM | One tool for npm/pip/go/nuget, Docker, Terraform and K8s |
| ◆ **OSV-Scanner** | Deps | Google's OSV vulnerability database |
| ◆ **SonarQube / SonarCloud** + SonarQube MCP | Quality gate + MCP | Tracks code smells, duplication and coverage over time |
| ○ **Snyk** (CLI + `snyk mcp`) | SCA + SAST + MCP | Strong fix advice. Free tier has limits |
| ○ CodeQL (GitHub Advanced Security) | SAST in CI | Deep semantic analysis on PRs |

## 4. Testing
| Tool | Type | Why |
|------|------|-----|
| ★ **Playwright MCP** + Playwright Test | MCP / E2E | The agent drives a real browser and writes E2E tests |
| ★ Vitest/Jest · pytest · go test · xUnit | Unit | Use your stack's standard runner with coverage turned on |
| ◆ `engineering:testing-strategy` skill, TDD skills (e.g. *superpowers*) | Skill | Plans what to test and enforces red-green-refactor |
| ◆ Testcontainers | Integration | Real databases and queues in tests |
| ○ Stryker / mutmut | Mutation testing | Checks that tests actually catch bugs |
| ★ **k6** (Grafana) + self-hosted perf hub | Load testing | JavaScript test scripts, SLO thresholds, results stored in Prometheus and shown in Grafana. One hub serves all projects (`infra/perf-hub/`) |

## 4b. Frontend design skills
| Tool | Type | Why |
|------|------|-----|
| ★ **DESIGN.md** ([VoltAgent/awesome-design-md](https://github.com/voltagent/awesome-design-md)) | Design spec file | Plain-text design system (tokens, components, tone) that agents follow. The repo has ready-made versions in the style of well-known products to start from |
| ★ **taste-skill** `design-taste-frontend` (Leonxlnx) | Skill | Raises the visual quality of frontend output and avoids the generic AI look. v2 is experimental; `-v1` is the legacy version |
| ★ **Emil Kowalski skill** (`emilkowalski/skill`) | Skill | Design-engineering guidance for animation, motion and interaction polish |
| ◆ **img2threejs** | Skill | Turns a single image into editable Three.js 3D code |

## 5. API & Postman collections
| Tool | Type | Why |
|------|------|-----|
| ★ **Postman MCP** (official, `@postman/postman-mcp-server` or remote `mcp.postman.com`) | MCP | Creates and updates collections, environments, mocks and specs from the agent |
| ★ **Newman** | CLI | Runs collections in the pre-commit gate and in CI |
| ◆ `openapi-to-postmanv2` | CLI | Generates a collection from `openapi.yaml` so they stay in sync |
| ◆ Spectral | Linter | Lints OpenAPI files against your style rules |
| ○ Bruno | Git-native alternative | Stores collections as plain files in the repo |

## 6. Logging, monitoring, Grafana
| Tool | Type | Why |
|------|------|-----|
| ★ **Grafana MCP** (`mcp/grafana`) | MCP | Queries Loki logs, Prometheus metrics, Tempo traces, dashboards, alerts and incidents |
| ★ **OpenTelemetry** SDKs | Instrumentation | Vendor-neutral traces, metrics and logs |
| ★ Grafana LGTM stack (Loki, Grafana, Tempo, Mimir/Prometheus) | Backend | Open source observability stack |
| ◆ **Sentry MCP** (`mcp.sentry.dev`) | MCP | Gives the agent production errors and stack traces |
| ◆ Structured logging: pino (Node), structlog (Python), Serilog (.NET), zap/slog (Go) | Library | JSON logs with trace IDs |
| ○ Datadog / New Relic MCPs | MCP | Use these if you're on those platforms |

## 7. Documentation frameworks (business + technical)
| Area | Framework |
|------|-----------|
| Architecture | **arc42** (12-section template) + **C4 model** (Context → Container → Component → Code) |
| Decisions | **ADR / MADR** |
| Developer docs structure | **Diátaxis** (tutorials, how-to, reference, explanation) |
| API | **OpenAPI 3.1**, **AsyncAPI** |
| Business analysis | **BABOK** (IIBA), BRD/PRD, **user stories (INVEST)**, **Gherkin/BDD**, MoSCoW |
| Business model / process | **Business Model Canvas**, **Lean Canvas**, **BPMN 2.0**, RACI, SWOT |
| Enterprise architecture | **TOGAF**, ArchiMate |
| Quality attributes | **ISO/IEC 25010** |
| Release | **Keep a Changelog**, **SemVer**, **Conventional Commits** |
| Ops | Google SRE practices: golden signals, RED/USE, SLO/SLI, blameless postmortems |

## 8. Security & OSINT-style frameworks (for standards)
The **OSINT Framework** (osintframework.com) is a curated, categorized map of intelligence tools.
These frameworks do the same job for security and engineering standards:

| Framework | Use it for |
|-----------|-----------|
| **OWASP ASVS** | Checklist of security requirements to verify (target L2) |
| **OWASP Top 10** / API Security Top 10 / LLM Top 10 | Main risk categories that reviews check against |
| **OWASP SAMM** | Measures how mature your secure development process is |
| **NIST SSDF (SP 800-218)** | Secure software development practices |
| **SLSA** + **SBOM (CycloneDX/SPDX)** | Supply-chain integrity (Trivy generates the SBOM) |
| **MITRE ATT&CK** / **CWE** / **CAPEC** | Common names for threats and weaknesses in reports |
| **STRIDE** threat modeling | Per-feature threat model template |
| **OSINT Framework**, OWASP **Amass**, **SpiderFoot** | External attack-surface recon. **Only use on domains and assets you own or are authorized to test** |
| **CIS Benchmarks** | Hardening for containers, cloud and OS |

## 9. Agent setup tips
- **Use hooks, not just instructions.** Agents can ignore rules written in `CLAUDE.md`/`AGENTS.md`. Hooks and git hooks enforce them every time. This kit includes both.
- **Keep CLAUDE.md and AGENTS.md short and in sync.** Put long checklists in `docs/` and link to them.
- **Install only the MCP servers you use.** Every server adds tools to the context and makes the agent's output worse.
- **Never let the agent use `--no-verify`.** It's blocked in `.claude/settings.json`.

## Sources
- [awesome-design-md — VoltAgent](https://github.com/voltagent/awesome-design-md)
- [img2threejs — skillsllm](https://skillsllm.com/skill/img2threejs)
- [emilkowalski/skill — skillselion](https://skillselion.com/skills/emilkowalski/skill)
- [Top 15 MCP Servers Every Developer Should Install in 2026 — DEV](https://dev.to/jangwook_kim_e31e7291ad98/top-15-mcp-servers-every-developer-should-install-in-2026-n1h)
- [10 Best MCP Servers for Developers in 2026 — travis.media](https://travis.media/blog/best-mcp-servers-developers/)
- [Best MCP Servers 2026: 12 Ranked Picks for Claude Code, Cursor, Codex — Totalum](https://www.totalum.app/blog/best-mcp-servers-2026)
- [Best Claude Code Plugins 2026 — Composio](https://composio.dev/content/top-claude-code-plugins)
- [Claude Code for Code Review: Best Plugins & Skills — DesignRevision](https://designrevision.com/blog/claude-code-code-review)
- [12 Best Claude Code Skills in 2026 — AY Automate](https://www.ayautomate.com/blog/best-claude-code-skills)
- [Grafana MCP docs — grafana.com](https://grafana.com/docs/grafana/next/developer-resources/mcp/)
- [Postman MCP — generate](https://learning.postman.com/docs/postman-ai/mcp-servers/generate.md)
- [SonarQube MCP Server — Sonar docs](https://docs.sonarsource.com/sonarqube-mcp-server/about-the-mcp-server)
- [Stop writing rules in AGENTS.md: use agent hooks — Evil Martians](https://evilmartians.com/chronicles/stop-writing-rules-in-agents-md-use-agent-hooks-and-nano-staged-instead.md)
- [Codex CLI code review & pre-commit workflows](https://codex.danielvaughan.com/2026/03/27/codex-cli-code-review-pr-integration/)
- [arc42 + C4 docs-as-code](https://www.naffy.io/arkadiusz-wrobel/architecture-documentation-system-arc42-c4-docs-as-code-520)
- [Extending Claude with skills and MCP servers — Anthropic](https://claude.com/blog/extending-claude-capabilities-with-skills-mcp-servers)
