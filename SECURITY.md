# Security policy

This project is designed for a single-user local workstation. The supported API is
loopback-only; do not expose it to a LAN, tunnel, reverse proxy, or public network.
See [the API security notes](docs/API.md#local-connection-and-browser-origins).

## Reporting a vulnerability

Do not publish exploit details, credentials, prompts, or private media in an issue.
If private vulnerability reporting is enabled for this repository, use the repository's
**Security** tab to create a private report. Otherwise, contact the maintainers privately
through their GitHub profile and include a minimal reproduction.

## Supported versions

Security fixes target the latest supported source on the default branch. Dependency and
workflow updates are reviewed before merging; GitHub Actions references are pinned to
full commit SHAs. The project does not guarantee security for unsupported forks,
modified deployments, third-party MCP servers, local models, or unverified integrations.
