# Changelog

## v0.1.3

- `docpack pack` now exits with an error instead of silently printing only the
  first chunk when packing splits the output. Use `-o <directory>` or `--json`
  to keep all chunks. Single-chunk standard output is unchanged.
