# dupecheck

A small, dependency-free Python command-line tool for finding duplicate files by content. It reports matches and estimated reclaimable space; it never deletes or changes files.

## Requirements

- Python 3.10 or newer

## Install

```console
python -m pip install .
```

## Usage

Scan the current directory (or pass another directory):

```console
dupecheck .
dupecheck ~/Pictures
```

Print machine-readable JSON:

```console
dupecheck --json ~/Pictures
```

Symbolic links are skipped by default. To scan through them, opt in with `--follow-symlinks`:

```console
dupecheck --follow-symlinks /path/to/folder
```

The scanner first groups files by size and then compares SHA-256 hashes in chunks, so it does not load whole files into memory. Hard links are counted only once. Permission and read errors are reported to stderr; a scan with errors exits nonzero, even if it found duplicates. Review reported paths yourself before taking any action—the tool is intentionally read-only.

## Development

```console
python -m unittest discover -s tests -v
```

## Contributing

Issues and pull requests are welcome. Please include a test for behavior changes and keep the scanner read-only.

## License

MIT. See [LICENSE](LICENSE).
