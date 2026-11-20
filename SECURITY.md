# Security policy

## Supported versions

plothero is in beta. Security fixes go into the latest release only.

| Version | Supported |
|---|---|
| Latest release | Yes |
| Older releases | No |

## Reporting a vulnerability

Please do not report security issues in public GitHub issues, pull
requests, or discussions.

Report them privately through
[GitHub Security Advisories](https://github.com/matteo-serafino/plothero/security/advisories/new)
(**Security > Report a vulnerability** on the repository page). Include:

- the affected plothero version and platform,
- a description of the issue and its impact,
- steps or a minimal script to reproduce it.

The discussion stays private in the advisory until a fix is released.
The advisory is then published and credits the reporter, unless they ask
otherwise.

## Verifying releases

Every wheel and sdist published to PyPI is built by the
[release workflow](https://github.com/matteo-serafino/plothero/blob/main/.github/workflows/release.yml)
and carries two attestations:

- a [PEP 740](https://peps.python.org/pep-0740/) attestation uploaded to
  PyPI through Trusted Publishing, shown on the PyPI file page under
  **Provenance**;
- a GitHub build provenance attestation, which you can check with the
  [GitHub CLI](https://cli.github.com/):

  ```bash
  gh attestation verify plothero-X.Y.Z-cp39-abi3-*.whl --repo matteo-serafino/plothero
  ```

See [Verifying a download](https://plothero.matteoserafino.com/installation/#verifying-a-download)
in the docs for details.
