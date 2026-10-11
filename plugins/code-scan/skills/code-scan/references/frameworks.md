# Framework catalogue and document templates

Keys are used in `> Based on: <keys> | <note>` lines. The generator (`scripts/docx/frameworks.json`) resolves them to names, editions and links and builds the cover table. Add a framework to `frameworks.json` before using a new key.

## Security testing and findings

| Key | Framework | Edition / source |
|---|---|---|
| `osint` | OSINT Framework | osintframework.com, open-source intelligence tool categories |
| `sp800115` | NIST SP 800-115 | Technical Guide to Information Security Testing and Assessment |
| `wstg` | OWASP Web Security Testing Guide | WSTG v4.2, Information Gathering (WSTG-INFO) |
| `codeReview` | OWASP Code Review Guide | version 2.0 |
| `asvs` | OWASP ASVS | Application Security Verification Standard 5.0 |
| `top10` | OWASP Top 10 | 2025 edition |
| `apiTop10` | OWASP API Security Top 10 | 2023 edition |
| `llmTop10` | OWASP Top 10 for LLM Applications | 2025 edition |
| `riskRating` | OWASP Risk Rating Methodology | likelihood x impact |
| `cwe` | CWE | MITRE Common Weakness Enumeration |
| `cvss` | CVSS | FIRST Common Vulnerability Scoring System v4.0 |
| `stride` | STRIDE | Microsoft threat modelling categories |
| `ssdf` | NIST SSDF | SP 800-218 Secure Software Development Framework v1.1 |
| `slsa` | SLSA | OpenSSF Supply-chain Levels for Software Artifacts v1.0 |
| `scorecard` | OpenSSF Scorecard | repository security checks |
| `samm` | OWASP SAMM | Software Assurance Maturity Model v2 |
| `secretsCs` | OWASP Secrets Management Cheat Sheet | OWASP Cheat Sheet Series |
| `loggingCs` | OWASP Logging Cheat Sheet | OWASP Cheat Sheet Series |
| `iso27001` | ISO/IEC 27001:2022 | Annex A information security controls |
| `sp80057` | NIST SP 800-57 | Recommendation for Key Management, Part 1 |
| `sp80063` | NIST SP 800-63B | Digital Identity Guidelines, authentication and lifecycle management |
| `oauth` | OAuth 2.0 and OpenID Connect | RFC 6749, RFC 9700 security best current practice, OpenID Connect Core 1.0 |

## Architecture and technical documentation

| Key | Framework | Edition / source |
|---|---|---|
| `arc42` | arc42 | architecture documentation template |
| `c4` | C4 model | context, container, component and deployment diagrams |
| `iso42010` | ISO/IEC/IEEE 42010:2022 | architecture description |
| `iso25010` | ISO/IEC 25010:2023 | product quality model |
| `iso5055` | ISO/IEC 5055:2021 | CISQ automated source code quality measures (maintainability, reliability, security, performance) |
| `mccabe` | McCabe cyclomatic complexity | T. J. McCabe, A Complexity Measure (1976) |
| `iso12207` | ISO/IEC/IEEE 12207:2017 | software life cycle processes |
| `iso29148` | ISO/IEC/IEEE 29148:2018 | requirements engineering |
| `iso29119` | ISO/IEC/IEEE 29119 | software testing |
| `cleanArch` | Clean Architecture | R. C. Martin, dependency rule and layers |
| `dotnetConv` | Microsoft .NET design guidelines | C# coding conventions and Framework Design Guidelines |
| `restGuide` | Microsoft REST API Guidelines | Azure and Microsoft REST API guidelines |
| `openapi` | OpenAPI Specification | version 3.1 |
| `rfc9457` | RFC 9457 | Problem Details for HTTP APIs (replaces RFC 7807) |
| `eip` | Enterprise Integration Patterns | G. Hohpe and B. Woolf |
| `ddd` | Domain-Driven Design | E. Evans, anti-corruption layer |
| `dmbok` | DAMA-DMBOK2 | Data Management Body of Knowledge, 2nd edition |
| `twelve` | The Twelve-Factor App | 12factor.net |
| `otel` | OpenTelemetry | logs, metrics and traces signals |
| `sre` | Google SRE | golden signals, alerting and blameless postmortems |
| `wcag` | WCAG 2.2 | W3C Web Content Accessibility Guidelines, level AA |
| `multiTenant` | Azure multitenant architecture guidance | Azure Architecture Center |
| `madr` | MADR | Markdown Architectural Decision Records |
| `diataxis` | Diátaxis | tutorials, how-to guides, reference, explanation |

## Delivery, change and operations

| Key | Framework | Edition / source |
|---|---|---|
| `iso9001` | ISO 9001:2015 | clause 7.5 documented information |
| `keepChangelog` | Keep a Changelog | version 1.1.0 |
| `semver` | Semantic Versioning | version 2.0.0 |
| `convCommits` | Conventional Commits | version 1.0.0 |
| `convComments` | Conventional Comments | labelled review comments |
| `googleReview` | Google Engineering Practices | code review guide |
| `trunk` | Trunk-based development | short-lived branches and release branches |
| `itil` | ITIL 4 | service management practices |
| `kcs` | Knowledge-Centered Service (KCS) | Consortium for Service Innovation |
| `scrum` | Scrum Guide | 2020 edition, Definition of Done |
| `dora` | DORA metrics | DevOps Research and Assessment delivery metrics |
| `space` | SPACE framework | developer productivity dimensions (Forsgren et al., 2021) |
| `raci` | RACI matrix | responsibility assignment |
| `openchain` | ISO/IEC 5230:2020 | OpenChain open source licence compliance |

## Business and governance

| Key | Framework | Edition / source |
|---|---|---|
| `babok` | BABOK Guide | IIBA Business Analysis Body of Knowledge v3 |
| `bmc` | Business Model Canvas | Strategyzer |
| `vpc` | Value Proposition Canvas | Strategyzer |
| `bpmn` | BPMN 2.0 | OMG Business Process Model and Notation |
| `iso31000` | ISO 31000:2018 | risk management guidelines |
| `gamp5` | ISPE GAMP 5 | Second Edition, risk-based approach to GxP computerized systems |
| `aiRmf` | NIST AI RMF | AI Risk Management Framework 1.0 |
| `iso42001` | ISO/IEC 42001:2023 | AI management system |
| `euAiAct` | EU AI Act | Regulation (EU) 2024/1689 |
## How to choose

- Use the default line from the templates below when the section is written that way.
- Change the note to say what was actually done (for example which OSINT categories were queried).
- Leave the line out when the section does not follow any framework (for example "Current focus").
- One line per section (H1 or H2). Several keys are fine; keep the note to one sentence.

## Template: Project Documentation (`/code-scan:scan`)

Application documentation for business and technical readers. Facts from code and configuration; no findings.

| # | Section | Default basis line |
|---|---|---|
| 1 | About this document | `> Based on: iso9001 \| purpose, audience, sources and version are controlled documented information.` |
| 2 | Business purpose | `> Based on: babok \| BABOK Strategy Analysis: business need and solution scope.` |
| 3 | Users and stakeholders | `> Based on: babok, raci \| stakeholder analysis and who is responsible for what.` |
| 4 | Business processes | `> Based on: babok, bpmn \| processes the system supports, with a Mermaid flowchart per main process.` |
| 5 | System overview | `> Based on: arc42 \| arc42 sections 1 Introduction and Goals and 3 Context and Scope.` |
| 6 | Architecture | `> Based on: arc42, c4 \| arc42 section 5 Building Block View with C4 context and container diagrams.` |
| 7 | Integrations and data flows | `> Based on: eip, arc42 \| arc42 section 3 technical context; flows as messaging patterns.` |
| 8 | Data | `> Based on: dmbok \| DAMA-DMBOK2 data modeling and storage.` |
| 9 | API | `> Based on: openapi, rfc9457, apiTop10 \| operations as in OpenAPI, errors as problem details, API inventory (API9:2023).` |
| 10 | Security model (as built) | `> Based on: asvs \| identities, roles and controls grouped by OWASP ASVS 5.0 chapters; facts only, findings are in the findings document.` |
| 11 | Environments and deployment | `> Based on: arc42, twelve \| arc42 section 7 Deployment View; Twelve-Factor config and dev/prod parity.` |
| 12 | Operations | `> Based on: itil, sre \| monitoring, incidents and changes; golden signals.` |
| 13 | External evidence (passive OSINT) | `> Based on: osint, sp800115, wstg \| OSINT Framework categories Domain Name, IP Address, Code Search and Archives; passive only, no request to the hosts.` |
| 14 | Getting started | `> Based on: diataxis \| a Diátaxis tutorial for a new developer.` |
| 15 | Glossary | `> Based on: arc42 \| arc42 section 12 Glossary.` |
| 16 | Change history | `> Based on: keepChangelog, semver \| one entry per documented change.` |

## Template: Security Scan Findings (`/code-scan:scan`)

Verified scanner results only. Restricted.

| # | Section | Default basis line |
|---|---|---|
| 1 | Summary | `> Based on: riskRating \| results rated by impact and likelihood after verification.` |
| 2 | Scope and method | `> Based on: sp800115, ssdf \| NIST SP 800-115 review techniques; automated analysis as in NIST SSDF PW.7.` |
| 3 | Code and workflow findings (SAST) | `> Based on: cwe, top10 \| results classified by CWE and the OWASP Top 10:2025.` |
| 4 | Secrets | `> Based on: cwe, secretsCs \| CWE-798; rotation first, then removal from code and history.` |
| 5 | Dependencies | `> Based on: top10, ssdf, openchain \| A03:2025 Software Supply Chain Failures; NIST SSDF RV.1 with reachability; licence status.` |
| 6 | CI/CD and repository settings | `> Based on: scorecard, slsa \| OpenSSF Scorecard checks and SLSA build integrity.` |
| 7 | Resolved since last version | `> Based on: ssdf \| NIST SSDF RV.2: fixed findings with the fixing commit.` |
| 8 | Coverage and limits | `> Based on: sp800115 \| limits of the assessment stated explicitly.` |
| 9 | Actions in order | `> Based on: ssdf \| NIST SSDF RV.2 remediate in risk order.` |

## Template: Technical Documentation (`/code-scan:technical`)

| # | Section | Default basis line | Must contain |
|---|---|---|---|
| 1 | About this document | `iso9001, iso42010` | audience, concerns, source commit |
| 2 | Introduction and goals | `arc42` (section 1) | purpose, quality goals, stakeholders |
| 3 | Constraints and tech stack | `arc42` (section 2) | languages, frameworks, libraries with versions from manifests, runtime and hosting |
| 4 | Context and scope | `arc42, c4` (section 3, C4 context) | context diagram, external systems, protocols |
| 5 | Solution structure | `arc42, cleanArch` (sections 4 and 5) | projects or packages, layers, dependency rules, C4 container diagram |
| 6 | Components | `arc42, c4` (section 5, C4 component) | one row per module: responsibility, entry points, files |
| 7 | Runtime flows | `arc42, bpmn` (section 6) | sequence diagram per main use case, flowchart per background process |
| 8 | Authentication and authorization flow | `asvs, sp80063, oauth` | every login, token, API-key and role path as sequence diagrams; where credentials are checked and stored |
| 9 | Database | `dmbok, arc42` | ER diagram, tables by area, keys, indexes, migrations, stored procedures |
| 10 | API catalogue | `openapi, rfc9457, apiTop10` | every route, method, auth requirement, request and response types |
| 11 | Integrations and jobs | `eip, arc42` | endpoint, protocol, trigger, schedule, retry and error handling, flowcharts |
| 12 | Configuration | `twelve` | every setting, its source and environment differences (names only, no values) |
| 13 | Logging and monitoring | `otel, loggingCs, sre` | what is logged where, metrics, alerts |
| 14 | Deployment | `arc42, c4, twelve` (section 7) | environments, pipelines, deployment diagram |
| 15 | Complexity and maintainability | `iso25010, iso5055, mccabe` | measured numbers: lines of code, files, cyclomatic complexity hotspots, coupling, duplication, with the tool used |
| 16 | Quality and technical debt | `iso25010, arc42` (sections 10 and 11) | quality characteristics, known debt, open questions |
| 17 | Architecture decisions | `madr` | decisions found in code or history, as short ADRs |
| 18 | Glossary | `arc42` (section 12) | domain and code terms |

## Template: System Findings (`/code-scan:findings`)

| # | Section | Default basis line |
|---|---|---|
| 1 | Executive summary | `> Based on: riskRating, cvss \| severity from impact and likelihood.` |
| 2 | Scope and method | `> Based on: sp800115, codeReview \| review techniques and the OWASP Code Review Guide method.` |
| 3 | Security findings | `> Based on: cwe, top10, asvs, apiTop10, stride \| classified by CWE, OWASP Top 10:2025 and ASVS 5.0; threats by STRIDE.` |
| 4 | Logic and correctness errors | `> Based on: cwe, iso25010 \| CWE classes; ISO/IEC 25010 functional suitability and reliability.` |
| 5 | Data integrity | `> Based on: cwe, dmbok \| data quality and consistency problems.` |
| 6 | Gaps and missing capabilities | `> Based on: asvs, ssdf, iso25010 \| controls and practices that are absent, not broken.` |
| 7 | Operational problems | `> Based on: itil, sre \| monitoring, jobs, recovery and support issues.` |
| 8 | Performance | `> Based on: iso25010 \| performance efficiency.` |
| 9 | Test gaps | `> Based on: iso29119 \| missing test levels and untested critical paths.` |
| 10 | Dependencies, configuration and CI | `> Based on: top10, ssdf, scorecard \| supply chain, configuration and pipeline issues.` |
| 11 | Remediation roadmap | `> Based on: ssdf \| NIST SSDF RV.2 and RV.3: risk order, root causes.` |
| 12 | Appendix: dismissed and verified items | `> Based on: sp800115 \| assessment reporting.` |
