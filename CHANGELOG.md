# Changelog

## Unreleased

- XML packing now counts the complete wrapper against the estimated token budget
  and splits only between documents. If one document cannot fit, packing fails
  before writing any chunks. Increase or omit `--max-tokens` in that case.

## v0.1.3

- `docpack pack` now exits with an error instead of silently printing only the
  first chunk when packing splits the output. Use `-o <directory>` or `--json`
  to keep all chunks. Single-chunk standard output is unchanged.
