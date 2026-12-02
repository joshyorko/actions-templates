# Settlement Check dogfood receipt

A developer copied an editable project, connected an official MCP client, found three settlement exceptions, fixed an invalid export and ran the customized application. The reference host displayed those same exception rows and accepted corrections inside the open iframe. Every operation used synthetic data. [Official client transcript](evidence/settlement-archive/mcp.json) · [Browser receipt](browser/README.md)

## Reproduce the packaged experience

Download the [current review ZIP](prototype/settlement-check-shorthand.zip). Its [build receipt](evidence/archive-shorthand.json) identifies all 13 members. The only member changed from the [browser-tested ZIP](prototype/settlement-check.zip) is the package manifest. The browser and timing observations below belong to that earlier [archive digest](evidence/archive.json). Stock Runtime 1.2.0 offers eight embedded IDs. This new app is distributed here as a local review download.

From the review workspace on Linux, with the installed Runtime and RCC:

```sh
dest=$(mktemp -d)
unzip -q review/prototype/settlement-check-shorthand.zip -d "$dest"
cd "$dest"
action-server start --address 127.0.0.1
```

Open the local Runtime or connect a streamable HTTP MCP client to its printed endpoint. In an MCP Apps host, choose **reconcile_settlement** and call it with both arguments omitted. Review the exception table. The Runtime stores inputs and run artifacts in its datadir. Use synthetic exports in shared environments. For the complete isolated proof, run the [generated skill](prototype/settlement-check/.cursor/skills/verify-settlement-check/SKILL.md). It supplies the local bearer, invokes the official client, tests an unauthenticated request and cleans up its own process group.

## Time a developer actually waits

Dakota NVIDIA ran the current extracted ZIP on Linux x86-64. Cold startup through the expected three exceptions took 12.737 s. A warm repeat took 3.347 s. The worker reported Python 3.12.12 and Core 1.1.1, and the declared test task passed. These measurements start at Runtime launch with an already extracted project. Browser recovery was exercised on the preceding ZIP. [Extracted shorthand archive receipt](evidence/shorthand-archive-native.json)

Wall-clock observations on Bluefin x86_64 on 2026-12-02. Each column is one run with independent worker and provider state. Each used Runtime 1.2.0, RCC 18.20.0, Python 3.12.12 and Core 1.1.1. The Node MCP client 2.0.0 and platform binaries were already installed. Internet, OS page caches, the extracted Runtime launcher and concurrent jobs were shared. These are observations for this host. They do not establish a performance ranking. [Source-copy receipt](evidence/settlement-final/receipt.json) · [Extracted ZIP receipt](evidence/settlement-archive/receipt.json)

| User-visible boundary | Source copy | Extracted ZIP replay |
|---|---:|---:|
| Stock embedded scaffold control, UV Native | 0.33 s | 0.44 s |
| Copy proposed app into empty project after sources are available | 0.0012 s | 0.0015 s |
| Cold RCC environment preparation plus Runtime import/discovery | 15.85 s | 26.43 s |
| Warm launch through registered REST route | 4.09 s | 4.08 s |
| Warm launch through validated sample result over MCP | 6.54 s | 7.01 s |
| Project copy through first useful result, including cold import | 22.62 s | 33.63 s |

The clock starts with local source bytes. It excludes downloading or extracting the template ZIP, installing developer tools, attaching the graphical host and human reading time. The two cold runs used distinct, empty Actions homes. The helper measured native scaffolding separately because the release cannot create this ID. The application needed zero business credentials and zero settings. Connecting an authenticated client required one endpoint and its bearer. Graphical proof also required an Apps host and the test host's local CORS origin.

## Operations

| Actor | Observable outcome |
|---|---|
| Agent | Discovered the tool and its linked HTML resource through the official SDK. The sample returned two matching references and exceptions of −450, −3500 and +1800 cents. Their sum equals the −2150-cent difference. |
| Operator | Revealed the short payment, missing payment and unexpected payment. Editing a duplicate produced a line-specific rejection. A correction in the same iframe returned four matches, two equal totals and $0.00 difference. See the [desktop](browser/sample.png) and [narrow layout](browser/narrow-balanced.png). |
| API consumer | A duplicate rejected the request. The next valid call in the same session returned two matches and 876 cents. A REST call without the key failed. Four Runtime result files were observed in the disposable datadir. |
| Developer | Changed the accepted header to `reference,usd` in the generated source, ran the public Actions CLI and reconciled 2350 cents. The stock test task and tests in the resolved worker passed. Cleanup removed the instance and its scratch directories. |

## What failed and changed

The first browser run displayed only `Unexpected error (ValueError)` for a duplicate. The same seven direct tests had passed. The app now translates its known input-validation exception to `actions.ActionError`. The official host returns the actionable line with a `500:` prefix. Keep the distinction between an expected domain error and a transport outage on the Runtime backlog. [Failure](browser/masked-error.tree.txt) · [Corrected response](browser/fixed-error.tree.txt)

Plugin 0.6.1's bootstrapper doctor rejected the 1.2.0 Runtime digest under its built-in release matrix. The skill uses the installed plugin's actual `verify_binary_before_execution(expected_sha256=...)` API, with independently verified release digests, before calling either binary. Its default bootstrapper MCP scaffold path remains unqualified for this pair. [Release evidence](evidence/releases.json) · [Verification code](prototype/settlement-check/.cursor/skills/verify-settlement-check/scripts/verify.py)

The first verification script read the Actions CLI wrapper as the domain result. The released CLI puts the result under `result` and the command outcome under `status`. The corrected verifier asserts both. A separate pair of builds with the released template packager produced identical archives on this host. The extracted ZIP reproduced the working application. Distribution signing, remote catalog updates, first-boot offline environment preparation and production deployment remain separate work.
