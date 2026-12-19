# UV Native Action

This template uses RCC's guarded provider-plan shorthand,
`package-managers: {conda: uv-runtime, pypi: uv}`. Python and the exact
`actions-core` pin are resolved without a Conda channel; the `conda-forge` key
names the single `python=X.Y.Z` that `uv-runtime` installs.

```sh
action-server start
```

The `echo` Action accepts and returns a typed string. Run the package with Actions Runtime
1.4.0, which bundles and requires RCC v18.20.0. Runtime 1.4.0 rejects a
shorthand `rcc.uv-version`, so the embedded UV 0.9.26 is used.
