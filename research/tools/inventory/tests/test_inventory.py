import json
import tempfile
import sys
import unittest
from datetime import date
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

import inventory


FIXTURES = Path(__file__).resolve().parent / "fixtures"


def make_row(**changes):
    row = {
        "source": "topic:test",
        "name": "Example",
        "url": "https://github.com/example/project",
        "description": "",
        "stars": 0,
        "last_push_date": "",
        "archived": False,
        "spdx_license": "",
        "topics": "",
    }
    row.update(changes)
    return row


class ProjectWordTests(unittest.TestCase):
    def test_project_words_are_in_one_editable_list(self):
        self.assertIsInstance(inventory.PROJECT_WORDS, list)
        required = {
            "legal", "law", "court", "case", "citation", "statute",
            "regulation", "rules", "family", "canada", "retrieval", "rag",
            "quote", "verification", "critic", "evaluator", "agent",
            "agentic", "workflow", "orchestrat", "router", "routing",
            "review", "optimizer", "skill", "github actions", "ci", "queue",
            "termux", "android", "phone", "llm", "fine-tune", "training",
            "small model", "local",
        }
        self.assertTrue(required.issubset(set(inventory.PROJECT_WORDS)))


class ScoringTests(unittest.TestCase):
    def test_keyword_activity_and_stars_are_named_in_reason(self):
        row = make_row(
            name="Legal Citation",
            description="A citation checker",
            stars=340,
            last_push_date="2026-11-20",
        )

        score, reason = inventory.score_row(row)

        self.assertEqual(score, 10)
        self.assertEqual(reason, "legal+citation; pushed 2026-11; 340 stars")

    def test_no_keyword_and_old_push_are_named_in_reason(self):
        row = make_row(
            name="Calendar utility",
            description="Displays holidays",
            last_push_date="2019-05-04",
        )

        score, reason = inventory.score_row(row)

        self.assertEqual(score, 0)
        self.assertEqual(reason, "no project words; last push 2019")

    def test_archived_repository_is_penalized(self):
        active = make_row(name="Agent", stars=100, last_push_date="2026-01-01")
        archived = make_row(
            name="Agent",
            stars=100,
            last_push_date="2026-01-01",
            archived=True,
        )

        active_score, active_reason = inventory.score_row(active)
        archived_score, archived_reason = inventory.score_row(archived)

        self.assertEqual(archived_score, active_score - 5)
        self.assertIn("archived", archived_reason)
        self.assertNotIn("archived", active_reason)

    def test_star_points_grow_logarithmically(self):
        low = make_row(stars=9)
        middle = make_row(stars=99)
        high = make_row(stars=999)

        low_score, _ = inventory.score_row(low)
        middle_score, _ = inventory.score_row(middle)
        high_score, _ = inventory.score_row(high)

        self.assertEqual((low_score, middle_score, high_score), (1, 2, 3))

    def test_keyword_matching_uses_word_boundaries(self):
        row = make_row(name="Agency specialist", description="No project phrase")

        score, reason = inventory.score_row(row)

        self.assertEqual(score, 0)
        self.assertIn("no project words", reason)

    def test_prefix_and_multiword_keywords_match(self):
        row = make_row(name="Orchestration and GitHub Actions", description="Fine-tune")

        score, reason = inventory.score_row(row)

        self.assertEqual(score, 6)
        self.assertIn("orchestrat", reason)
        self.assertIn("github actions", reason)
        self.assertIn("fine-tune", reason)


class LinkExtractionTests(unittest.TestCase):
    def test_readme_links_are_unique_and_in_first_seen_order(self):
        markdown = (FIXTURES / "readme.md").read_text(encoding="utf-8")

        links = inventory.extract_readme_links(markdown)

        self.assertEqual(links, [
            "https://github.com/acme/legal-citation",
            "https://example.com/agent-workflow",
            "https://example.org/reference-link",
            "https://example.net/bare-link",
        ])

    def test_page_links_exclude_same_site_urls(self):
        page = (FIXTURES / "page.html").read_text(encoding="utf-8")

        links = inventory.extract_page_links(
            page, "https://www.rezolve.ai/blog/example"
        )

        self.assertEqual(links, [
            "https://outside.example/model",
            "https://another.example/tool",
        ])


class NormalizationTests(unittest.TestCase):
    def test_repository_is_normalized_to_csv_fields(self):
        repo = {
            "full_name": "acme/example",
            "html_url": "https://github.com/acme/example",
            "description": "Example repository",
            "stargazers_count": 12,
            "pushed_at": "2026-02-03T04:05:06Z",
            "archived": False,
            "license": {"spdx_id": "MIT"},
            "topics": ["agent", "workflow"],
        }

        row = inventory.normalize_repository(repo)

        self.assertEqual(set(row), {
            "source", "name", "url", "description", "stars",
            "last_push_date", "archived", "spdx_license", "topics",
        })
        self.assertEqual(row["name"], "acme/example")
        self.assertEqual(row["stars"], 12)
        self.assertEqual(row["last_push_date"], "2026-02-03")
        self.assertEqual(row["spdx_license"], "MIT")
        self.assertEqual(row["topics"], "agent; workflow")


def load_fixture(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def repo(name, stars=0, pushed="2026-01-01T00:00:00Z", **changes):
    value = {
        "full_name": name,
        "html_url": f"https://github.com/{name}",
        "description": "",
        "stargazers_count": stars,
        "pushed_at": pushed,
        "archived": False,
        "license": {"spdx_id": "MIT"},
        "topics": [],
    }
    value.update(changes)
    return value


class FakeClient:
    def __init__(self, topic_responses=None, org_pages=None, repos=None,
                 readmes=None, texts=None):
        self.topic_responses = list(topic_responses or [])
        self.org_pages = org_pages or {}
        self.repos = repos or {}
        self.readmes = readmes or {}
        self.texts = texts or {}
        self.json_calls = []
        self.text_calls = []

    def get_json(self, path, query=None):
        self.json_calls.append((path, dict(query or {})))
        if path == "/search/repositories":
            return self.topic_responses.pop(0)
        if path.startswith("/orgs/"):
            page = int((query or {}).get("page", 1))
            return self.org_pages.get(page, [])
        if path.endswith("/readme"):
            return self.readmes[path]
        if path in self.repos:
            return self.repos[path]
        raise KeyError(path)

    def get_text(self, url):
        self.text_calls.append(url)
        return self.texts[url]


class TopicCollectorTests(unittest.TestCase):
    def test_split_date_range_halves_a_range_at_the_ceiling(self):
        start = date(2020, 1, 1)
        end = date(2020, 12, 31)

        ranges = inventory.split_date_range(start, end, 1000)

        self.assertEqual(len(ranges), 2)
        self.assertEqual(ranges[0][0], start)
        self.assertLess(ranges[0][1], end)
        self.assertEqual(ranges[1][0].toordinal(), ranges[0][1].toordinal() + 1)
        self.assertEqual(ranges[1][1], end)
        self.assertEqual(inventory.split_date_range(start, end, 5), [(start, end)])

    def test_topic_splits_ranges_at_the_search_ceiling(self):
        early = [repo(f"acme/early-{i}") for i in range(5)]
        late = [repo(f"acme/late-{i}") for i in range(5)]
        client = FakeClient(topic_responses=[
            {"total_count": 1000, "items": []},
            {"total_count": 5, "items": early},
            {"total_count": 5, "items": late},
        ])
        sleeps = []

        result = inventory.collect_topic("prolog", client, sleep=sleeps.append)

        self.assertEqual(len(result.rows), 10)
        self.assertEqual(result.reported_total, 10)
        self.assertTrue(result.total_matches)
        self.assertTrue(sleeps)

    def test_topic_paginates_and_matches_reported_total(self):
        first = [repo(f"acme/p{i}") for i in range(100)]
        second = [repo(f"acme/p{i}") for i in range(100, 150)]
        client = FakeClient(topic_responses=[
            {"total_count": 150, "items": first},
            {"total_count": 150, "items": second},
        ])
        sleeps = []
        rows = []
        day = date(2026, 1, 1)

        reported = inventory._collect_topic_range(
            "evaluator", day, day, client, sleeps.append, rows
        )

        self.assertEqual(len(rows), 150)
        self.assertEqual(reported, 150)
        self.assertEqual(len(sleeps), 1)

    def test_topic_uses_recorded_fixture(self):
        client = FakeClient(topic_responses=[load_fixture("topic_search.json")])

        result = inventory.collect_topic("legal", client, sleep=lambda _: None)

        self.assertEqual(len(result.rows), 2)
        self.assertEqual(result.rows[0]["name"], "acme/legal-citation")
        self.assertEqual(result.rows[0]["source"], "topic:legal")
        self.assertTrue(result.total_matches)

    def test_topic_deduplicates_overlapping_pages(self):
        first = [repo(f"acme/p{i}") for i in range(100)]
        second = [repo("acme/p99")] + [repo(f"acme/p{i}") for i in range(100, 150)]
        client = FakeClient(topic_responses=[
            {"total_count": 150, "items": first},
            {"total_count": 150, "items": second},
        ])
        rows = []
        day = date(2026, 1, 1)

        inventory._collect_topic_range(
            "prolog", day, day, client, lambda _: None, rows
        )

        names = [row["name"] for row in rows]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(len(rows), 150)


class OrgCollectorTests(unittest.TestCase):
    def test_org_reads_every_page(self):
        client = FakeClient(org_pages={
            1: load_fixture("org_repos_page_1.json"),
            2: load_fixture("org_repos_page_2.json"),
            3: [],
        })

        result = inventory.collect_org("acme", client, sleep=lambda _: None)

        self.assertEqual([row["name"] for row in result.rows],
                         ["acme/one", "acme/two", "acme/three"])
        self.assertEqual(result.reported_total, 3)
        self.assertTrue(result.total_matches)
        self.assertEqual(result.source, "org:acme")


class AwesomeCollectorTests(unittest.TestCase):
    def test_awesome_rows_and_github_metadata(self):
        client = FakeClient(
            readmes={"/repos/acme/awesome/readme": load_fixture("readme.json")},
            repos={"/repos/acme/legal-citation": load_fixture("repository.json")},
        )

        result = inventory.collect_awesome("acme/awesome", client, sleep=lambda _: None)

        self.assertEqual([row["url"] for row in result.rows], [
            "https://github.com/acme/legal-citation",
            "https://example.com/tool",
        ])
        github_row, plain_row = result.rows
        self.assertEqual(github_row["stars"], 340)
        self.assertEqual(github_row["spdx_license"], "MIT")
        self.assertEqual(github_row["source"], "awesome:acme/awesome")
        self.assertEqual(plain_row["stars"], 0)
        self.assertEqual(plain_row["name"], "example.com/tool")
        self.assertEqual(result.reported_total, 2)
        self.assertTrue(result.total_matches)


class PageCollectorTests(unittest.TestCase):
    def test_page_extracts_links_into_rows(self):
        page = (FIXTURES / "page.html").read_text(encoding="utf-8")
        url = "https://www.rezolve.ai/blog/example"
        client = FakeClient(texts={url: (page, 200)})

        result = inventory.collect_page(url, client, sleep=lambda _: None)

        self.assertEqual([row["url"] for row in result.rows], [
            "https://outside.example/model",
            "https://another.example/tool",
        ])
        self.assertEqual(result.reported_total, 2)
        self.assertTrue(result.total_matches)

    def test_page_failure_emits_one_could_not_open_row(self):
        url = "https://www.rezolve.ai/blog/example"
        failure = load_fixture("page_error.json")
        client = FakeClient(texts={url: (failure["text"], failure["status"])})

        result = inventory.collect_page(url, client, sleep=lambda _: None)

        self.assertEqual(len(result.rows), 1)
        self.assertIn("could not open", result.rows[0]["reason"])
        self.assertIn("403", result.rows[0]["reason"])
        self.assertEqual(result.rows[0]["url"], url)
        self.assertTrue(result.total_matches)


class OutputTests(unittest.TestCase):
    def test_csv_header_and_values_are_stable(self):
        rows = [{
            "source": "topic:legal",
            "name": "acme/legal-citation",
            "url": "https://github.com/acme/legal-citation",
            "description": "Legal citation checker",
            "stars": 340,
            "last_push_date": "2026-11-20",
            "archived": False,
            "spdx_license": "MIT",
            "topics": "legal; citation",
            "score": 10,
            "reason": "legal+citation; pushed 2026-11; 340 stars",
        }]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rows.csv"
            inventory.write_csv(path, rows)

            self.assertEqual(
                path.read_text(encoding="utf-8"),
                (FIXTURES / "inventory_rows.csv").read_text(encoding="utf-8"),
            )

    def test_summary_lists_counts_and_top_ten_by_score(self):
        rows = [
            make_row(name=f"repo-{i}", score=i, url=f"https://github.com/acme/r{i}")
            for i in range(12)
        ]
        result = inventory.InventoryResult(
            source="topic:legal",
            link="https://github.com/topics/legal",
            rows=rows,
            reported_total=12,
            total_matches=True,
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "SUMMARY.md"
            inventory.write_summary(path, [result], cutoff=8)
            text = path.read_text(encoding="utf-8")

        self.assertIn("https://github.com/topics/legal", text)
        self.assertIn("12", text)
        self.assertIn("repo-11 (11)", text)
        self.assertIn("repo-2 (2)", text)
        self.assertNotIn("repo-1 (1)", text)

    def test_summary_flags_a_count_mismatch(self):
        rows = [make_row(name="repo-a", score=9), make_row(name="repo-b", score=9)]
        result = inventory.InventoryResult(
            source="topic:citation-verification",
            link="https://github.com/topics/citation-verification",
            rows=rows,
            reported_total=3,
            total_matches=False,
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "SUMMARY.md"
            inventory.write_summary(path, [result], cutoff=8)
            text = path.read_text(encoding="utf-8")

        self.assertIn("MISMATCH", text)
        self.assertIn("2", text)
        self.assertIn("3", text)


class CliTests(unittest.TestCase):
    def test_directory_list_covers_every_requested_source(self):
        self.assertEqual(len(inventory.DIRECTORIES), 28)
        labels = [inventory.directory_label(entry) for entry in inventory.DIRECTORIES]
        self.assertIn("topic:evaluator-optimiser", labels)
        self.assertIn("org:neo4j", labels)
        self.assertIn("awesome:yenanjing/awesome-model-routing", labels)
        self.assertIn("page:https://openrouter.ai/collections/free-models", labels)
        self.assertIn("topic:coding-rules", labels)

    def test_only_restricts_execution(self):
        client = FakeClient(topic_responses=[load_fixture("topic_search.json")])
        with tempfile.TemporaryDirectory() as tmp:
            code = inventory.main(
                ["--output-dir", tmp, "--only", "topic:legal-research"],
                client_factory=lambda: client,
            )
            files = sorted(path.name for path in Path(tmp).glob("*.csv"))
            summary = (Path(tmp) / "SUMMARY.md").read_text(encoding="utf-8")

        self.assertEqual(code, 0)
        self.assertEqual(files, ["topic-legal-research.csv"])
        self.assertIn("topic:legal-research", summary)
        self.assertNotIn("org:neo4j", summary)
        self.assertEqual(len(inventory.DIRECTORIES), 28)


if __name__ == "__main__":
    unittest.main()