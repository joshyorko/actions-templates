# Rattler + UV Action

The guarded `rcc.package-managers` shorthand selects Rattler as the
environment owner and UV as the PyPI installer. RCC normalizes it into two
ordered layers: Rattler resolves Python and `zlib` from the named
`conda-forge` channel in `rcc.channels`, then UV installs the exact PyPI
`actions-core` pin. To use a private channel, select its configured name, such as
`approved-default`, and configure the channel endpoint in RCC.
Keep the HTTPS URL, credentials, CA policy, and proxy
settings in the operator profile, not this package file. RCC keeps TLS
verification enabled and fails rather than silently switching providers.

Micromamba is another supported first-layer provider for packages that require
Conda link scripts. This example chooses Rattler so native and PyPI packages
remain in separate ordered layers.
