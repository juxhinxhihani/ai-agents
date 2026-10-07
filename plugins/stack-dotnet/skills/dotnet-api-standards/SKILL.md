---
name: dotnet-api-standards
description: Use when writing or reviewing ASP.NET Core HTTP APIs - endpoints, validation, error responses (ProblemDetails), result pattern, pagination, versioning, authorization policies and OpenAPI. Not for Blazor UI or gRPC.
---

# ASP.NET Core API standards

## Endpoint shape
- Minimal APIs grouped per feature (`app.MapGroup("/api/v1/orders").WithTags("Orders")`) or thin controllers; pick one style per solution.
- Every endpoint: explicit route, verb, typed request/response, `.Produces<T>()`/`.ProducesProblem()` metadata, an authorization policy (or explicit `.AllowAnonymous()`), and a name for links.
- Status codes: 200 read, 201 + `Location` create, 204 no content, 400 validation, 401/403 auth, 404 not found, 409 conflict, 422 business rule, 429 rate limit.

## Validation
- Validate at the edge (FluentValidation or `IValidatableObject`/data annotations on request DTOs) and enforce invariants again in Domain.
- Reject unknown enum values, trim strings, bound lengths and page sizes, validate IDs format. Never bind directly to EF entities (over-posting).

## Errors: RFC 9457 ProblemDetails
- `builder.Services.AddProblemDetails()` + `app.UseExceptionHandler()` + `app.UseStatusCodePages()`.
- Map expected failures with a result type (`Result<T>` / `ErrorOr`) to ProblemDetails with a stable `type` URI and `errors` dictionary for validation. Never leak stack traces or SQL in responses; log them with a trace id instead and return it as `traceId`.

## Pagination and filtering
- Cursor or page/size with a max size (e.g. 100). Return `items`, `page`, `pageSize`, `totalCount` (or `nextCursor`). Stable ordering with a unique tiebreaker.

## Versioning
- URL segment (`/api/v1/...`) via Asp.Versioning; deprecate with `Sunset`/`Deprecation` headers before removal. Breaking changes need a new version.

## Security
- Authentication: JWT bearer / OIDC; validate issuer, audience, lifetime, signing keys. Authorization: named policies and resource-based checks for every object access (prevent IDOR).
- Rate limiting (`AddRateLimiter`), CORS allowlist (never `AllowAnyOrigin` with credentials), HTTPS + HSTS, request size limits, antiforgery for cookie auth.

## OpenAPI
- `AddOpenApi()` (Microsoft.AspNetCore.OpenApi), document schemas, examples and auth schemes; keep the spec in CI and run contract tests (Newman or Schemathesis) on change.

## Checklist before commit
Endpoints authorized, inputs validated, ProblemDetails for every error path, pagination bounded, OpenAPI updated, integration test per endpoint (happy path + main failure), no secrets in config.
