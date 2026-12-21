"""Tests for the harvest writers, the summary and the night run. Offline.

Nothing here touches the network: the fetcher is replaced by one that answers
from the fixtures on disk.
"""

import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path

HARVEST_DIR = Path(__file__).resolve().parents[1]
if str(HARVEST_DIR) not in sys.path:
    sys.path.insert(0, str(HARVEST_DIR))

import harvest  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"
UTC = dt.timezone.utc

INDEX_HEADER = "arxiv_id,date,title,first_author,categories,topics,link,github_links,abstract"
STATUS_HEADER = "arxiv_id,tier,reason,updated"


def fixture_bytes(name):
    return (FIXTURES / name).read_bytes()


class FakeFetcher:
    """Answers with a fixture, chosen by a piece of the URL.

    Each route has a first answer and a later answer, so a source that is
    asked once per topic gives its papers once and empty answers after that.
    """

    def __init__(self, routes):
        self.routes = list(routes)
        self.used = {}
        self.urls = []
        self.budget = harvest.ByteBudget()
        self.gaps = {}
        self.rate_limited = set()

    def set_gap(self, host, seconds):
        self.gaps[host] = seconds

    def get(self, url, headers=None):
        self.urls.append(url)
        for part, payload, later in self.routes:
            if part in url:
                count = self.used.get(part, 0)
                self.used[part] = count + 1
                data = payload if count == 0 else later
                if isinstance(data, Exception):
                    raise data
                self.budget.add(len(data))
                return data
        raise harvest.HarvestError("no route for %s" % url)


ARXIV_ROUTE = (
    "export.arxiv.org",
    fixture_bytes("arxiv_feed.xml"),
    b"<feed xmlns='http://www.w3.org/2005/Atom'/>",
)
OPENALEX_ROUTE = (
    "api.openalex.org",
    fixture_bytes("openalex_works.json"),
    b'{"results": []}',
)
S2_ROUTE = (
    "api.semanticscholar.org",
    fixture_bytes("semanticscholar_papers.json"),
    b'{"data": []}',
)
HF_ROUTE = ("huggingface.co", fixture_bytes("hf_daily_papers.json"), b"[]")


def sample_paper(**overrides):
    base = {
        "arxiv_id": "2612.02448",
        "date": "2026-12-05",
        "title": "Lost in the Middle",
        "first_author": "Ada Lovelace",
        "categories": "cs.CL",
        "topics": [1],
        "link": "https://arxiv.org/abs/2612.02448",
        "github_links": "",
        "abstract": "We study the lost in the middle problem.",
        "doi": "10.48550/arxiv.2612.02448",
        "source": "arxiv",
    }
    base.update(overrides)
    return base


class WriterTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_index_rows_are_appended_and_the_old_rows_stay(self):
        path = self.root / "index.csv"
        path.write_text(
            INDEX_HEADER + "\n2612.00001,2026-12-01,Old,Author,cs.CL,1,link,,\n",
            encoding="utf-8",
        )
        harvest.append_index_rows(path, [sample_paper()])
        lines = path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[0], INDEX_HEADER)
        self.assertEqual(lines[1].split(",")[0], "2612.00001")
        self.assertEqual(lines[2].split(",")[0], "2612.02448")
        self.assertEqual(lines[2].split(",")[5], "1")

    def test_status_rows_are_unread_with_the_run_date(self):
        path = self.root / "status.csv"
        path.write_text(STATUS_HEADER + "\n", encoding="utf-8")
        harvest.append_status_rows(path, [sample_paper()], "2026-12-06")
        lines = path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[0], STATUS_HEADER)
        self.assertEqual(lines[1], "2612.02448,unread,,2026-12-06")

    def test_the_ledger_gets_one_line_per_paper(self):
        path = self.root / "seen_ids.txt"
        path.write_text("arxiv:2612.00001\n", encoding="utf-8")
        harvest.append_ledger(path, [sample_paper()])
        lines = path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[0], "arxiv:2612.00001")
        self.assertIn("arxiv:2612.02448", lines[1])
        self.assertIn("title:", lines[1])

    def test_a_file_without_a_final_newline_is_still_read_as_csv(self):
        path = self.root / "index.csv"
        path.write_text(INDEX_HEADER + "\n2612.00001,2026-12-01,Old", encoding="utf-8")
        harvest.append_index_rows(path, [sample_paper()])
        text = path.read_text(encoding="utf-8")
        self.assertIn("\n2612.02448,", text)


class SummaryTest(unittest.TestCase):
    def result(self, **overrides):
        base = {
            "night": "2026-12-06",
            "dry_run": False,
            "new_papers": 2,
            "counts_by_source": {"arxiv": 1, "hf": 1},
            "counts_by_topic": {1: 1, 7: 1},
            "skipped": {"already seen": 2, "no topic match": 1},
            "errors": [],
            "bytes": 2048,
            "battery": {"percent": 85, "charging": True},
            "network": "wifi",
            "stopped": None,
        }
        base.update(overrides)
        return base

    def test_the_summary_gives_the_counts_the_pull_request_body_needs(self):
        text = harvest.summary_text(self.result())
        self.assertIn("Night harvest 2026-12-06", text)
        self.assertIn("New papers: 2", text)
        self.assertIn("By source: arxiv 1, hf 1", text)
        self.assertIn("By topic: 1: 1, 7: 1", text)
        self.assertIn("Skipped: 3", text)
        self.assertIn("already seen 2", text)
        self.assertIn("Errors: none", text)

    def test_the_summary_lists_the_errors(self):
        text = harvest.summary_text(self.result(errors=["openalex: HTTP 429"]))
        self.assertIn("openalex: HTTP 429", text)

    def test_the_summary_says_when_the_guard_stopped_the_run(self):
        text = harvest.summary_text(self.result(stopped="outside the night window"))
        self.assertIn("outside the night window", text)


class CollectTest(unittest.TestCase):
    def test_every_source_gives_its_papers(self):
        fetcher = FakeFetcher(
            [ARXIV_ROUTE, OPENALEX_ROUTE, S2_ROUTE, HF_ROUTE]
        )
        papers, errors, by_source = harvest.collect_papers(
            fetcher,
            ["arxiv", "openalex", "s2", "hf"],
            (dt.date(2026, 11, 30), dt.date(2026, 12, 6)),
        )
        self.assertEqual(errors, [])
        self.assertEqual(len(by_source["arxiv"]), 2)
        self.assertEqual(len(by_source["openalex"]), 2)
        self.assertEqual(len(by_source["s2"]), 2)
        self.assertEqual(len(by_source["hf"]), 2)
        self.assertEqual(len(papers), 8)

    def test_one_broken_source_does_not_stop_the_others(self):
        fetcher = FakeFetcher(
            [
                ARXIV_ROUTE,
                ("api.openalex.org", harvest.HarvestError("openalex said no"), b""),
                HF_ROUTE,
            ]
        )
        papers, errors, by_source = harvest.collect_papers(
            fetcher,
            ["arxiv", "openalex", "hf"],
            (dt.date(2026, 11, 30), dt.date(2026, 12, 6)),
        )
        self.assertEqual(len(errors), 1)
        self.assertIn("openalex", errors[0])
        self.assertEqual(by_source["openalex"], [])
        self.assertEqual(len(by_source["arxiv"]), 2)

    def test_the_arxiv_url_carries_the_date_window(self):
        fetcher = FakeFetcher([ARXIV_ROUTE])
        harvest.collect_papers(
            fetcher,
            ["arxiv"],
            (dt.date(2026, 11, 30), dt.date(2026, 12, 6)),
        )
        url = fetcher.urls[0]
        self.assertIn("submittedDate", url)
        self.assertIn("202611300000", url)
        self.assertIn("202612062359", url)

    def test_the_openalex_url_carries_the_contact_address(self):
        fetcher = FakeFetcher([OPENALEX_ROUTE])
        harvest.collect_papers(
            fetcher,
            ["openalex"],
            (dt.date(2026, 11, 30), dt.date(2026, 12, 6)),
            mailto="someone@example.test",
        )
        self.assertIn("mailto=someone%40example.test", fetcher.urls[0])

    def test_the_openalex_url_has_no_contact_address_when_there_is_none(self):
        fetcher = FakeFetcher([OPENALEX_ROUTE])
        harvest.collect_papers(
            fetcher,
            ["openalex"],
            (dt.date(2026, 11, 30), dt.date(2026, 12, 6)),
        )
        self.assertNotIn("mailto", fetcher.urls[0])


class NightRunTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "research" / "arxiv" / "2026").mkdir(parents=True)
        (self.root / "research" / "library").mkdir(parents=True)
        (self.root / "research" / "arxiv" / "2026" / "index.csv").write_text(
            INDEX_HEADER + "\n", encoding="utf-8"
        )
        (self.root / "research" / "library" / "status.csv").write_text(
            STATUS_HEADER + "\n", encoding="utf-8"
        )
        (self.root / "research" / "arxiv" / "2026" / "seen_ids.txt").write_text(
            "", encoding="utf-8"
        )

    def tearDown(self):
        self.temp.cleanup()

    def args(self, *extra):
        return harvest.parse_args(
            [
                "--repo-root",
                str(self.root),
                "--date",
                "2026-12-06",
                "--source",
                "hf",
                "--checkpoint",
                str(self.root / "checkpoint.json"),
            ]
            + list(extra)
        )

    def fetcher(self):
        return FakeFetcher([HF_ROUTE])

    def test_a_dry_run_changes_nothing(self):
        result, papers = harvest.harvest_night(
            self.args("--dry-run"),
            fetcher=self.fetcher(),
            battery={"percent": 80, "charging": True},
            network="wifi",
            now=dt.datetime(2026, 12, 6, 12, 0, tzinfo=UTC),
        )
        self.assertEqual(len(papers), 2)
        self.assertEqual(result["new_papers"], 2)
        index = (self.root / "research" / "arxiv" / "2026" / "index.csv").read_text()
        self.assertEqual(index.splitlines(), [INDEX_HEADER])

    def test_a_dry_run_still_reports_the_readings(self):
        result, _papers = harvest.harvest_night(
            self.args("--dry-run"),
            fetcher=self.fetcher(),
            battery={"percent": 80, "charging": True},
            network="wifi",
            now=dt.datetime(2026, 12, 6, 12, 0, tzinfo=UTC),
        )
        self.assertIn("80%", harvest.summary_text(result))
        self.assertIn("wifi", harvest.summary_text(result))

    def test_the_rows_are_written_to_the_library(self):
        args = self.args()
        _result, papers = harvest.harvest_night(
            args,
            fetcher=self.fetcher(),
            battery={"percent": 90, "charging": True},
            network="wifi",
            now=dt.datetime(2026, 12, 6, 9, 0, tzinfo=UTC),
        )
        harvest.apply_rows(self.root, papers, "2026-12-06")
        index = (self.root / "research" / "arxiv" / "2026" / "index.csv").read_text()
        status = (self.root / "research" / "library" / "status.csv").read_text()
        ledger = (self.root / "research" / "arxiv" / "2026" / "seen_ids.txt").read_text()
        self.assertIn("2612.02448,2026-12-01", index)
        self.assertIn("2612.09999,2026-12-03", index)
        self.assertIn("2612.02448,unread,,2026-12-06", status)
        self.assertIn("arxiv:2612.02448", ledger)

    def test_the_same_paper_is_not_added_twice(self):
        args = self.args()
        _result, papers = harvest.harvest_night(
            args,
            fetcher=self.fetcher(),
            battery={"percent": 90, "charging": True},
            network="wifi",
            now=dt.datetime(2026, 12, 6, 9, 0, tzinfo=UTC),
        )
        harvest.apply_rows(self.root, papers, "2026-12-06")
        _result, again = harvest.harvest_night(
            args,
            fetcher=self.fetcher(),
            battery={"percent": 90, "charging": True},
            network="wifi",
            now=dt.datetime(2026, 12, 6, 10, 0, tzinfo=UTC),
        )
        self.assertEqual(again, [])

    def test_the_run_continues_during_the_day(self):
        result, papers = harvest.harvest_night(
            self.args(),
            fetcher=self.fetcher(),
            battery={"percent": 90, "charging": True},
            network="wifi",
            now=dt.datetime(2026, 12, 6, 18, 0, tzinfo=UTC),
        )
        self.assertEqual(len(papers), 2)
        self.assertIsNone(result["stopped"])

    def test_the_run_stops_without_wifi(self):
        result, papers = harvest.harvest_night(
            self.args(),
            fetcher=self.fetcher(),
            battery={"percent": 90, "charging": True},
            network="mobile",
            now=dt.datetime(2026, 12, 6, 9, 0, tzinfo=UTC),
        )
        self.assertEqual(papers, [])
        self.assertIn("Wi-Fi", result["stopped"])

    def test_the_run_stops_on_a_low_battery(self):
        result, papers = harvest.harvest_night(
            self.args(),
            fetcher=self.fetcher(),
            battery={"percent": 10, "charging": False},
            network="wifi",
            now=dt.datetime(2026, 12, 6, 9, 0, tzinfo=UTC),
        )
        self.assertEqual(papers, [])
        self.assertIn("charging", result["stopped"])

    def test_force_runs_during_the_day_when_conditions_are_met(self):
        _result, papers = harvest.harvest_night(
            self.args("--force"),
            fetcher=self.fetcher(),
            battery={"percent": 10, "charging": True},
            network="wifi",
            now=dt.datetime(2026, 12, 6, 18, 0, tzinfo=UTC),
        )
        self.assertEqual(len(papers), 2)

    def test_the_checkpoint_remembers_the_papers_so_far(self):
        args = self.args()
        harvest.harvest_night(
            args,
            fetcher=self.fetcher(),
            battery={"percent": 90, "charging": True},
            network="wifi",
            now=dt.datetime(2026, 12, 6, 9, 0, tzinfo=UTC),
        )
        state = harvest.load_checkpoint(self.root / "checkpoint.json")
        self.assertEqual(state["night"], "2026-12-06")
        self.assertEqual(len(state["papers"]), 2)

    def test_the_limit_caps_the_new_papers(self):
        _result, papers = harvest.harvest_night(
            self.args("--limit", "1"),
            fetcher=self.fetcher(),
            battery={"percent": 90, "charging": True},
            network="wifi",
            now=dt.datetime(2026, 12, 6, 9, 0, tzinfo=UTC),
        )
        self.assertEqual(len(papers), 1)


class Result:
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


class FakeRunner:
    """Stands in for git and gh."""

    def __init__(self, fail=()):
        self.calls = []
        self.fail = list(fail)

    def __call__(self, args, cwd=None):
        args = list(args)
        self.calls.append(args)
        if args[:2] == ["gh", "pr"]:
            return Result(
                stdout="https://github.com/someonee12345678-hue/Opencode-/pull/9\n"
            )
        if args[0] == "git" and len(args) > 1 and args[1] in self.fail:
            return Result(returncode=1, stderr="the command did not work")
        if args[0] in self.fail:
            return Result(returncode=1, stderr="the command did not work")
        return Result()


class PublishTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_the_branch_is_made_from_the_newest_main(self):
        runner = FakeRunner()
        harvest.prepare_branch(self.root, "harvest/2026-12-06", run=runner)
        self.assertEqual(runner.calls[0][:3], ["git", "fetch", "origin"])
        self.assertIn(
            ["git", "checkout", "-B", "harvest/2026-12-06", "origin/main"],
            runner.calls,
        )

    def test_the_pull_request_is_opened_as_a_draft(self):
        runner = FakeRunner()
        url = harvest.open_pull_request(
            self.root,
            "someonee12345678-hue/Opencode-",
            "harvest/2026-12-06",
            "Library: harvest 2026-12-06 (3 new papers)",
            "Night harvest 2026-12-06",
            run=runner,
        )
        created = [call for call in runner.calls if call[:2] == ["gh", "pr"]]
        self.assertEqual(len(created), 1)
        self.assertIn("--draft", created[0])
        self.assertIn("harvest/2026-12-06", created[0])
        self.assertIn("Night harvest 2026-12-06", created[0])
        self.assertEqual(
            url, "https://github.com/someonee12345678-hue/Opencode-/pull/9"
        )

    def test_a_failing_command_is_reported(self):
        runner = FakeRunner(fail=["push"])
        with self.assertRaises(harvest.HarvestError):
            harvest.open_pull_request(
                self.root,
                "someonee12345678-hue/Opencode-",
                "harvest/2026-12-06",
                "Title",
                "Body",
                run=runner,
            )

    def test_the_title_names_the_night_and_the_count(self):
        self.assertEqual(
            harvest.pull_request_title("2026-12-06", 3),
            "Library: harvest 2026-12-06 (3 new papers)",
        )


class ArgumentTest(unittest.TestCase):
    def test_the_source_names_are_understood(self):
        self.assertEqual(harvest.resolve_sources("arxiv"), ["arxiv"])
        self.assertEqual(harvest.resolve_sources("semanticscholar"), ["s2"])
        self.assertEqual(harvest.resolve_sources("huggingface"), ["hf"])
        self.assertEqual(
            harvest.resolve_sources("all"), ["arxiv", "openalex", "s2", "hf"]
        )

    def test_an_unknown_source_is_refused(self):
        with self.assertRaises(SystemExit):
            harvest.parse_args(["--source", "ssrn"])

    def test_the_limit_defaults_to_the_night_cap(self):
        self.assertEqual(harvest.parse_args([]).limit, harvest.MAX_NEW_PAPERS)

    def test_the_page_cap_defaults_to_the_arxiv_cap(self):
        self.assertEqual(harvest.parse_args([]).max_pages, harvest.ARXIV_PAGES)

    def test_the_page_cap_is_read_from_the_command_line(self):
        self.assertEqual(harvest.parse_args(["--max-pages", "1"]).max_pages, 1)

    def test_a_page_cap_below_one_is_refused(self):
        with self.assertRaises(SystemExit):
            harvest.parse_args(["--max-pages", "0"])


if __name__ == "__main__":
    unittest.main()
