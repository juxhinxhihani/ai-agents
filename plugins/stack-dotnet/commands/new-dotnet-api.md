---
description: Scaffold a Clean Architecture ASP.NET Core API that builds and passes its tests
argument-hint: "<Name> [target-dir]"
---
Create a new .NET API named $ARGUMENTS.

1. Check `dotnet --version` (needs the .NET 10 SDK) and that the target folder does not exist.
2. Run `"${CLAUDE_PLUGIN_ROOT}/scripts/new-dotnet-api.sh" $ARGUMENTS`. It creates src/{Domain,Application,Infrastructure,Api}, tests/Api.Tests, Directory.Build.props, .editorconfig, a ping and health endpoint with tests, then builds and runs the tests.
3. Follow the dotnet-solution-structure and dotnet-api-standards skills for everything you add next.
4. Report the created tree and the test result. Do not commit unless asked.
