# clients/rbal (seed)

Prepared content for the `client-rbal` catalog. It is a seed, not the long-term home:

1. `AGENT_HUB_URL=... AGENT_HUB_ADMIN_TOKEN=<admin PAT> scripts/new-client.sh rbal "RBAL"` creates the `client-rbal` catalog and the private repository `agent-plugins-rbal`. Because this folder exists, the new repository starts from `clients/rbal/plugin/` instead of the empty client template, and version 0.1.0 is published right away.
2. From then on `agent-plugins-rbal` is the source of truth (release with tags `v<version>` there). Delete this folder in the same pull request that records the onboarding.

Without a separate repository (quick start): create the catalog under Catalogs in the hub UI (kind client, slug `client-rbal`), then `AGENT_HUB_PUBLISH_TOKEN=<PAT with catalog:publish> scripts/publish_plugin.sh clients/rbal/plugin client-rbal`.

Grant `client-rbal` to the people who work on Luka micro-frontends (Users and access), then wire a repository with `agent-hub init-repo . --client rbal`.
