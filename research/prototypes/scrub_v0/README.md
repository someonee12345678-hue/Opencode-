# Local name-scrub gate

This prototype replaces names and common identifiers on the device before text
can go to an AI model. It uses Python 3 and the standard library. The fixtures
are fictional. The prototype runs offline and has no network or model-send code.

- Court-style placeholders are consistent per person within a matter. Restore
  them only on the device when showing a model's answer.
- The mapping between real values and placeholders is the most sensitive file
  in the system. Never send, print or log it. The matter file is written with
  owner-only permissions on POSIX.
- Receipts contain placeholders, entity types, counts and the confirmation bit.
  They carry no matched text.
- Run quote checking locally on the original text.
- Measure accuracy on scrubbed text because placeholders change token counts.
- Nothing is sent until the person taps Send on the confirm screen. The
  calling app must also clear known leaks and obtain confirmation for flagged
  detections before sending.

## Run locally

From this directory, with `matter.json` in a device-local directory:

```sh
python3 cli.py scrub --people fixtures/made_up_people.json --matter matter.json fixtures/made_up_affidavit.txt > scrubbed.txt
python3 cli.py restore --matter matter.json scrubbed.txt
python3 cli.py forget --matter matter.json
python3 -m unittest discover -s tests
```

`scrub` writes scrubbed text to stdout and the receipt to stderr. It uses the
intake file to create a matter on the first run. `restore` writes restored text
to the local terminal, using each placeholder's primary form. Keep that output
on the device. `forget` deletes the mapping file.

For a confirm screen, use `scrub(text, matter)` and `preview(text, result)` to
show where replacements occur. Keep the original, the mapping and the values
returned by `leak_check` on the device. Use `gate` to check send readiness.
Pass `confirmed_flags=True` after the person reviews the flagged people and
places, and `confirmed=True` only after they tap Send. Advance only when
`ready` is true. The CLI supports local inspection and has no confirm screen.

Known names match by whole word regardless of case. When multiple people
share an identical alias, the first intake entry supplies its placeholder.
List names explicitly when a bare surname would be ambiguous. The exact
fictional citation “Rule 9-1 of the Example Family Rules” keeps its title
intact. Dates are replaced only near birth labels. If an ordinary date equals
a birth date already in the matter, the leak check still holds the send.
The leak check looks for known values. Review the preview for anything the
detectors may have missed.

## Optional Presidio

To provision optional person and location detection before going offline:

```sh
pip install presidio-analyzer
python -m spacy download en_core_web_lg
```

Detection runs only when Presidio imports and the installed English spaCy model
loads. Without it, the standard-library tests still run and the live Presidio
test is skipped.
