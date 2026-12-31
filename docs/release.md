# Release procedure

Chrona 0.1.0 is published on [PyPI](https://pypi.org/project/chrona/0.1.0/).
Version 0.1.1 is in preparation. Publishing requires maintainer authorization
and configuration on the package indexes.

## Configure trusted publishing

1. Confirm maintainer access to the existing `chrona` projects on
   TestPyPI and PyPI.
2. Create GitHub environments named `testpypi` and `pypi`. Restrict
   deployment to version tags and require maintainer approval for production.
3. Register a trusted publisher on each index (pending publisher for a new
   project), with owner `shishir881`, repository `chrona`, workflow
   `release.yml`, and the corresponding environment name.
4. Protect release tags and confirm hosted CI and the clean-install gate.

See the official [trusted publisher registration guide](https://docs.pypi.org/trusted-publishers/adding-a-publisher/)
and [publishing workflow guide](https://docs.pypi.org/trusted-publishers/using-a-publisher/).

## Validate and publish

A manual dispatch of Release distributions builds and checks the wheel and
source distribution. A version tag matching the package version triggers
the release sequence:

1. Run the locked dependency setup, release gate, strict docs build and
   distribution metadata checks.
2. Upload the built artifacts to TestPyPI using GitHub's OIDC identity.
3. Download the TestPyPI wheel without dependencies, verify it matches the
   original artifact byte for byte, and install it with each backend in
   separate clean environments. Resolve dependencies from the normal package
   index and run the audit and CLI smoke checks using
   `scripts/release_smoke.py`.
4. Following the production environment approval, publish the same built
   artifacts to PyPI.

Confirm the package version, published artifacts and release notes before
announcing the release. The [0.1.0 tag workflow](https://github.com/shishir881/chrona/actions/runs/52481182184)
completed successfully. Verify the current trusted-publisher configuration
and the integrated patch revision before creating the next release tag.
