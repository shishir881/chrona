# Security policy

Chrona 0.1.x is the initial release series. Report suspected security
vulnerabilities privately using the repository's
[security advisory page](https://github.com/shishir881/chrona/security/advisories).
If private reporting is unavailable, request a private contact through the
repository without revealing vulnerability details.

Include the affected version, reproduction steps, expected impact and any
relevant configuration. Remove credentials and confidential data.

Chrona executes supplied Python callables and imported TOML references with
the privileges of the invoking user. Worker isolation limits execution time
and isolates audit runs. Only audit code and configuration you trust.
