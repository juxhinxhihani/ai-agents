#!/usr/bin/env bash
# Scaffold a Clean Architecture ASP.NET Core API that builds and passes its tests.
# Usage: new-dotnet-api.sh <Name> [target-dir]
set -euo pipefail
NAME="${1:?usage: new-dotnet-api.sh <Name> [target-dir]}"
[[ "$NAME" =~ ^[A-Z][A-Za-z0-9.]*$ ]] || { echo "Name must be PascalCase (letters, digits, dots)" >&2; exit 1; }
TARGET="${2:-$NAME}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
command -v dotnet >/dev/null || { echo "dotnet SDK not found" >&2; exit 1; }
[ -e "$TARGET" ] && { echo "$TARGET already exists" >&2; exit 1; }

mkdir -p "$TARGET" && cd "$TARGET"
cp "$HERE/templates/Directory.Build.props" "$HERE/templates/.editorconfig" .
dotnet new gitignore >/dev/null
dotnet new sln -n "$NAME" >/dev/null
SLN="$(ls "$NAME".sln* | head -1)"

dotnet new classlib -n "$NAME.Domain" -o "src/$NAME.Domain" >/dev/null
dotnet new classlib -n "$NAME.Application" -o "src/$NAME.Application" >/dev/null
dotnet new classlib -n "$NAME.Infrastructure" -o "src/$NAME.Infrastructure" >/dev/null
dotnet new web -n "$NAME.Api" -o "src/$NAME.Api" >/dev/null
dotnet new xunit -n "$NAME.Api.Tests" -o "tests/$NAME.Api.Tests" >/dev/null
rm -f src/*/Class1.cs tests/*/UnitTest1.cs

dotnet sln "$SLN" add src/*/*.csproj tests/*/*.csproj >/dev/null
dotnet add "src/$NAME.Application" reference "src/$NAME.Domain" >/dev/null
dotnet add "src/$NAME.Infrastructure" reference "src/$NAME.Application" "src/$NAME.Domain" >/dev/null
dotnet add "src/$NAME.Api" reference "src/$NAME.Application" "src/$NAME.Infrastructure" >/dev/null
dotnet add "tests/$NAME.Api.Tests" reference "src/$NAME.Api" >/dev/null
dotnet add "tests/$NAME.Api.Tests" package Microsoft.AspNetCore.Mvc.Testing >/dev/null

cat > "src/$NAME.Domain/Marker.cs" <<CS
namespace $NAME.Domain;

/// <summary>Domain layer: entities, value objects and invariants. No framework references.</summary>
public static class DomainMarker;
CS
cat > "src/$NAME.Application/Marker.cs" <<CS
namespace $NAME.Application;

/// <summary>Application layer: use cases, DTOs, validators and ports.</summary>
public static class ApplicationMarker;
CS
cat > "src/$NAME.Infrastructure/Marker.cs" <<CS
namespace $NAME.Infrastructure;

/// <summary>Infrastructure layer: persistence and external services implementing application ports.</summary>
public static class InfrastructureMarker;
CS
cat > "src/$NAME.Api/Program.cs" <<CS
var builder = WebApplication.CreateBuilder(args);
builder.Services.AddProblemDetails();
builder.Services.AddHealthChecks();

var app = builder.Build();
app.UseExceptionHandler();
app.UseStatusCodePages();
app.MapHealthChecks("/health/live");
app.MapGet("/api/v1/ping", () => TypedResults.Ok(new { status = "ok" })).WithName("Ping");
await app.RunAsync();

/// <summary>Entry point, public for WebApplicationFactory.</summary>
public partial class Program;
CS
cat > "tests/$NAME.Api.Tests/PingTests.cs" <<CS
using System.Net;
using Microsoft.AspNetCore.Mvc.Testing;

namespace $NAME.Api.Tests;

public sealed class PingTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    [Fact]
    public async Task Ping_WhenCalled_ReturnsOk()
    {
        using var client = factory.CreateClient();
        using var response = await client.GetAsync(new Uri("/api/v1/ping", UriKind.Relative));
        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
    }

    [Fact]
    public async Task HealthLive_WhenCalled_ReturnsOk()
    {
        using var client = factory.CreateClient();
        using var response = await client.GetAsync(new Uri("/health/live", UriKind.Relative));
        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
    }
}
CS
dotnet build "$SLN" -nologo -v quiet
dotnet test "$SLN" -nologo -v quiet
echo "Created $NAME in $(pwd)"
