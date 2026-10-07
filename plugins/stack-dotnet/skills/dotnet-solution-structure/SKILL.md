---
name: dotnet-solution-structure
description: Use when creating or reorganizing a .NET solution, adding a project, or deciding where code belongs (Api, Application, Domain, Infrastructure, Tests) with Clean Architecture dependency rules. Not for single-file scripts.
---

# .NET solution structure (Clean Architecture)

## Layout
```
src/
  <Name>.Api/             ASP.NET Core host: endpoints, DI composition root, middleware, OpenAPI
  <Name>.Application/     use cases (commands/queries), DTOs, validators, ports (interfaces)
  <Name>.Domain/          entities, value objects, domain events, invariants. No framework references
  <Name>.Infrastructure/  EF Core DbContext, migrations, repositories, external clients, implements ports
tests/
  <Name>.Domain.Tests/        pure unit tests
  <Name>.Application.Tests/   use cases with fakes
  <Name>.Api.Tests/           WebApplicationFactory + Testcontainers integration tests
Directory.Build.props   Directory.Packages.props   .editorconfig   global.json (optional)   <Name>.slnx
```

## Dependency rules (enforce, do not just document)
| Project | May reference |
|---|---|
| Domain | nothing (BCL only) |
| Application | Domain |
| Infrastructure | Application, Domain |
| Api | Application, Infrastructure (composition root only) |
| Tests | the layer under test (+ test utilities) |

Enforce with a test (`tests/<Name>.Architecture.Tests`) that reflects over assemblies and fails on forbidden references, or NetArchTest. Never reference Infrastructure from Application to "save time".

## Rules
- One use case per class (`CreateOrder`, `GetOrderById`), each with its request, response and validator. Keep controllers/endpoints thin: map HTTP to the use case and back.
- Domain entities protect invariants (private setters, factory methods, `Result` for expected failures). No data annotations in Domain.
- Interfaces live where they are consumed (Application ports), implementations in Infrastructure.
- Configuration: strongly typed options (`IOptions<T>` + `ValidateOnStart`), secrets from environment/user-secrets/Key Vault, never in appsettings committed files.
- Use `Directory.Build.props` and `Directory.Packages.props` from `${CLAUDE_PLUGIN_ROOT}/templates/` so every project shares nullable, analyzers and package versions.

## Scaffold
`/stack-dotnet:new-dotnet-api <Name>` runs `${CLAUDE_PLUGIN_ROOT}/scripts/new-dotnet-api.sh <Name>`: creates the layout above, wires references, adds the props files and a health endpoint test, then builds and runs the tests.

## Existing repositories
Do not move projects in a feature branch. Propose the target layout in an ADR, then migrate one bounded context at a time. Gate only changed files when the repo has a warning baseline.
