# Actions Templates

| Application | First useful result |
|---|---|
| [Settlement Check](review/prototype/settlement-check/README.md) | Explain missing, unexpected and short payments across two CSV exports. |
| [CSV Import Preflight](applications/csv-import-preflight/README.md) | Find duplicate keys, malformed rows and missing fields before importing an export. |

Run the versioned applications with Actions Runtime 1.4.0, RCC 18.20.0 and Actions Core 1.1.2. Both accept synthetic inputs without service credentials. The [distribution guide](distribution/README.md) covers deterministic archives, the Runtime 1.4.0 catalog contract, digest-verified installation and the two-application MCP journey.

Contributors can run the [maintenance robot](maintenance-robot/README.md) to audit every active manifest and stage dependency proposals. The eight inherited starters remain regression fixtures outside the distribution catalog. Historical pins and receipts in [the design review](review/README.md) document the original applications and prototype archives.
