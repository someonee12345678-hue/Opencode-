# TIMING IN A GITHUB ACTIONS VM — 2026-12

FOR: Micah (timing item 4 of #202) · FROM: OpenCode (measurement) · ABOUT: wall time, CPU and RAM for the two test commands and a 1-page harvest dry run on a GitHub Actions runner.

**Scope.** This is issue #218, split from #202 (6 Dec). Item 4 only: measure, do not research. One run of each command, on the `ubuntu-latest` VM that ran this issue. The harvest defaults are unchanged: `--max-pages` defaults to the existing 25 pages, so the phone's night run behaves as before.

## The runner

| Reading | Value |
|---|---|
| `nproc` | 4 |
| `lscpu` CPU | AMD EPYC 9V74 80-Core Processor, 4 vCPU (2 cores × 2 threads), x86_64, Microsoft hypervisor |
| `free -m` | 15,983 MiB total, 13,935 MiB available, 3,071 MiB swap |
| Python | 3.14.4 |
| Date | 2026-12-07 |

GitHub allocates the VM, so another `ubuntu-latest` run can land on a different CPU. The wall times below are for this VM only.

## Method

Each command ran once under `/usr/bin/time -v`, which prints `Elapsed (wall clock)`, `User time`, `System time`, `Maximum resident set size` and `Percent of CPU`. "Max RSS" is the largest single process in the command. The full test command is the fixed `Opencode-` command from `phone/README.md` and `phone/phone_runner.py` (`OPENCODE_TEST_SCRIPT`), not a guessed one.

## Results

| # | Command | Wall | User | Sys | Max RSS | CPU | What limits it |
|---|---|---|---|---|---|---|---|
| 1 | `python3 phone/test_phone_runner.py` | 8.74 s | 8.44 s | 0.30 s | 47,532 KB (46.4 MiB) | 100% | CPU |
| 2 | full `Opencode-` test command | 9.57 s | 9.03 s | 0.48 s | 42,020 KB (41.0 MiB) | 99% | CPU |
| 3 | harvest dry run, arXiv, 1 page | 3.48 s | 0.11 s | 0.01 s | 33,160 KB (32.4 MiB) | 3% | the source's 3 s politeness gap |

All three exited 0.

### Command 2, broken down

The fixed command is:

```
python3 -m unittest discover -s research/library/tests \
  && python3 phone/crush/test_install_text.py \
  && python3 -m unittest discover -s phone/harvest/tests \
  && python3 phone/test_phone_runner.py
```

| Step | Result |
|---|---|
| `research/library/tests` | Ran 43 tests in 0.284 s, OK |
| `phone/crush/test_install_text.py` | Ran 18 tests in 0.002 s, OK |
| `phone/harvest/tests` | Ran 151 tests in 0.327 s, OK |
| `phone/test_phone_runner.py` | Ran 278 tests in 8.610 s, OK |

The phone-runner suite is 8.61 s of the 9.57 s total; the other three suites together are about 0.6 s. That is why command 1 and command 2 are almost the same wall time.

### Command 3, the 1-page harvest

```
python3 phone/harvest/harvest.py --dry-run --source arxiv --max-pages 1 \
  --checkpoint /tmp/opencode/timing/checkpoint.json
```

It made exactly one arXiv request and fetched 50 rows. Output: 0 new papers, 50 skipped (42 already seen, 8 no topic match), no errors, 0.1 MB of a 50 MB cap. The run still took 3.48 s because the first request waits the fixed 3 s host gap (`HOST_GAPS["export.arxiv.org"] = 3.0`); user plus system time was 0.12 s, so the CPU's share is 3%.

`--max-pages` is arXiv-only: OpenAlex and Semantic Scholar ask one page per topic and Hugging Face asks one board, so they had no page loop to cap. The run was limited to `--source arxiv` so the number is comparable to the earlier #202 arXiv figure.

## What limits each command

- **Both test commands are CPU-bound.** They use one core for under 10 s and about 41–47 MiB. They sit far inside the GitHub job's 75-minute limit, the 6-hour Actions job cap, and the phone runner's 120 s check of its own code.
- **The harvest is network- and rate-limit-bound.** With one page it is 3.48 s wall but only 0.12 s of CPU. The 25-page default has a floor of about 75 s just from 3 s spacing between arXiv requests, before request time and backoff.
- **The earlier #202 number fits that limit.** A 5-item arXiv dry run took about 3 min 30 s (210 s) because `--limit` caps papers kept, not pages fetched: it paged up to 25 pages at 3 s per host. The same measurement is quoted in `research/architecture/DOCKER_OFFPHONE_2026-12.md` §4.
- **The new flag removes that cost for a test.** `--max-pages 1` turns the 25-page worst case into one request: 3.48 s instead of minutes. The default is still 25, so nothing changes for the night run.

## The phone

No phone timing is committed in this repository. The runner logs only the first line of each job (`phone/phone_runner.py:2700`) and does not record a job duration, and no `~/phone-runner.log` is checked in. The only phone-side number already on record is the prior #202 report: a 5-item arXiv dry run of about 3 min 30 s. It is not re-measured here.

The exact steps to get fresh phone times with `JOB: test`:

1. In the private `someonee12345678-hue/workflows` repository, open an issue.
2. Make the body:

   ```
   JOB: test
   REPO: Opencode-
   ```

3. Add the `phone-job` label. The runner watches only that label, syncs `Opencode-`, then runs the fixed command above.
4. Read the job's comment. It gives the exit code and the last 40 lines, and each unittest suite prints `Ran N tests in X.XXXs`, so those per-suite times are the phone's numbers. The `test` job does not print wall, user, system or max RSS.

For the columns this file uses, the same fixed command under `/usr/bin/time -v` does report them; on the phone that means a `JOB: shell` (only when shell is switched on in the Folder Agent app and the author is on the allowlist) running `/usr/bin/time -v sh -c '<fixed command>'`.
