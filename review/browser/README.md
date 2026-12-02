# Drive Settlement Check in an MCP Apps host

The actual client is the MCP Apps v2.0.3 basic host. The upstream renderer, iframe sandbox and Apps bridge run in Chromium. The Runtime release supplies a four-file test adapter for an authenticated loopback connection and bounded logging. The client package is `@modelcontextprotocol/client` 2.0.0. The test uses ordinary tool discovery, tool calls and a resource read. There is no application web server.

## Repeat the browser journey

1. Start Settlement Check with the prototype's instructions. Use a disposable bearer and add `--cors-allow-origin http://localhost:8080` to the local Runtime start command. Store the bearer in a private file. The reference host accepts 16–256 letters, digits, underscores or hyphens.
2. From this review workspace, run the following on Linux with Git, Python 3, Node, npm and curl. The source checkout must contain the published Runtime 1.2.0 commit. The helper downloads the pinned upstream host into an empty scratch directory, verifies its 16 source files and applies the reviewed transport adapter. Keep ports 8080 and 8081 available.

   ```sh
   scratch=$(mktemp -d)
   review/browser/reference-host /path/to/actions "$scratch" http://127.0.0.1:18094/mcp
   ```

3. Visit `http://localhost:8080`. Paste the throwaway key into **Disposable test key**, then select **Connect**. The host clears this password field after connecting. Select **reconcile_settlement**, leave both inputs at their defaults and choose **Call Tool**.
4. Read the three exception rows and compare the two total amounts. The reference host exposes Runtime's built-in Canvas and catalog tools alongside the application.
5. In the application, change **Settlement CSV** to the following and choose **Compare payments**. The report disappears and an alert identifies line 3. The fields retain your edits.

   ```csv
   reference,amount
   INV-401,120.00
   INV-401,120.00
   ```

6. Paste the entire **Ledger CSV** into **Settlement CSV** and choose **Compare payments** again. Confirm four exact matches, two $227.50 totals and a zero difference. No reload or new session is needed.
7. Disconnect the host, close the test tab, and press Ctrl-C in the terminal that started the host. Stop your dedicated Runtime.

## Evidence

The browser exercised the application on synthetic data. `sample.tree.txt` records the exact result rows. `masked-error.tree.txt` preserves the initial recovery defect. `recovery.tree.txt` records correction of the same input. `sample.png` and `narrow-balanced.png` show the reference host at desktop and 390 CSS pixels. The narrow check covers layout and control accessibility in Chromium. ChatGPT, a native phone and production deployment require independent qualification.

The installed Runtime informed the open client at `/mcp`. For automation, the authorized temporary key file was transferred into the host's password input in memory using a disposable test file chooser. No credential appears in these artifacts.

[Upstream reference host](https://github.com/modelcontextprotocol/ext-apps/tree/82221c0c8ce7661efa6771c9d461511b1650495f/examples/basic-host) · [Release adapter](https://github.com/joshyorko/actions/tree/9ac8bc591422e12a3a6e583cbac07a12b09e387a/docs/program/evidence/actions-next-327/storage-resume-20261025/a44-managed-host)

The initial app raised `ValueError`. Runtime obscured its detail. The final adapter maps expected validation failures to `actions.ActionError`. The same browser then received an actionable duplicate-reference error with source and line, prefixed by Runtime's `500:` text. The actual MCP HTTP POST returned 200 with a tool error. The application accepted a correction in the existing iframe and recomputed the expected balance. See [fixed error](fixed-error.tree.txt) and [final correction](final-recovery.txt).

The packaged app repeated this journey with Python 3.12.12 and Core 1.1.1. All 13 archive members matched their extracted bytes. The same iframe showed the initial exceptions, the location of the invalid row and the corrected balance. [Exact archive replay](archive-recovery.txt) · [Archive identity](../evidence/archive.json)
