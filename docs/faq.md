# Frequently asked questions

## Why is my overall verdict UNDETERMINED?

By default every registered detector is requested. Some need a fitted
pipeline, a transform, a split, entity IDs or publication lag declarations.
Supply the required context or select the checks you intend to run using
`detectors=[...]`. Inspect the finding's reason and the report's scope.

## Does CLEAR certify my model?

CLEAR covers the completed check and its reported scope. Chrona audits
feature code and supplied evaluation context, without training your
prediction model. See [scope and limits](scope.md).

## Why is my honest split failing strict mode?

Strict mode returns exit code 2 for a CLEAR report when
`scope.depth_measured` is false. A horizon-only gap check can be CLEAR
while the overall report still lacks a depth measurement.
See [LK202](detectors/lk202.md) and [CLI exit codes](cli.md#exit-codes).

## Can I audit a fitted sklearn pipeline?

Yes. Pass the actually fitted transformer as `pipeline` and supply its
train/test split. LK102 compares its observed output against cloned
reference fits. See [LK102](detectors/lk102.md) for the details.

## Which backend should I install?

Choose pandas or polars. Both are supported for v0.1 tabular audits; installing
both enables the parity checks. NumPy adapter groundwork exists for future
array support.

## Is a user-supplied transform sandboxed?

The isolated worker provides fault isolation and a time budget. It runs
with your privileges. Use trusted code, including configuration imports.
