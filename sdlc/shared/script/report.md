# report

Extracts data for a human: a CSV for a spreadsheet, a JSON for another tool, a summary table on screen. It follows [`script.md`](../script.md); this doc adds what is particular to the kind.

| Axis             | Contract                                                   |
| ---------------- | ---------------------------------------------------------- |
| Writes           | None to the system it reads; only its own output file      |
| Interactive      | No                                                         |
| Resumable        | No                                                         |
| Environment gate | None: a report runs unprompted on a non-production profile |
| Exit `OK`        | The output is written                                      |

**Starts from** [`templates/command.py`](templates/command.py) with `writes=False`.

**Output**: `--format csv|json|table` (a setting, `table` by default) and `--out <path>`; without `--out`, the output goes to stdout after the banner. A CSV has a header row and one row per record; a JSON is an array of objects. The `Result:` line counts the rows and names the file.

**Secrets and personal data**: the masking covers the profile's secrets, not the data. Ask before a report writes personal data to a file, and never write a production report's file under the repository.

**Verification**: lint, types, `--help` and a run against a non-production profile when one is filled in.
