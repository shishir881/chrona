# Python API

Import the public entry point with `import chrona`. The following reference
is generated from the package source so signatures follow the implementation.

::: chrona.api.audit

## Split positions

::: chrona.context.SplitIndices
    options:
      members:
        - from_positions
        - as_dict

## Reports and findings

::: chrona.report.AuditReport
    options:
      members:
        - to_json
        - to_text
        - exit_code

::: chrona.report.Finding
    options:
      members: false

::: chrona.report.Evidence
    options:
      members: false

## Verdict and reason enums

::: chrona.report.Verdict

::: chrona.report.Reason

The [report schema](schema/README.md) defines the canonical JSON representation.
The [CLI reference](cli.md) documents the same exit-code rules used by
`AuditReport.exit_code()`.
