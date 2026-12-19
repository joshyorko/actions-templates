# CSV Import Preflight

Before importing an order export, check for duplicate identifiers, missing values and inconsistent column counts. Run `python preflight.py` for a synthetic rejection report. Both occurrences of a duplicate need review. Correct the export and rerun with `python preflight.py orders.csv --key order_id --require customer`. Exit codes are 0 for ready, 1 for rejected rows and 2 for an invalid input. Source line numbers refer to the final physical line of each CSV record.

The independently versioned `0.2.0` release is qualified with Actions Runtime `1.4.0`, RCC `18.20.0` and Actions Core `1.1.2`.

For human or agent access run `action-server start --address 127.0.0.1` here. In the Runtime UI choose **check_import** and run the sample, or connect a streamable HTTP MCP client to the printed endpoint and invoke the same tool. Supply the local bearer when prompted. Correct rejected rows in your source and resubmit. To customize, add business checks in `preflight.py` and run `action-server devenv task test` and `action-server devenv task lint`. The pinned Ruff in `rcc.dev-dependencies` is installed only in the local development environment; Runtime 1.4.0's managed deployment compiler rejects development dependencies. Use synthetic exports for shared demonstrations. Runtime run history can retain inputs.
