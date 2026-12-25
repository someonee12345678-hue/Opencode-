"""Safe GitHub intake and reconciliation for the Copilot coding-agent lane.

The lane deliberately does not execute, push, merge, or publish GitHub
objects. Copilot creates the branch and draft PR; this module creates intake
issues, observes explicitly-associated PRs, maintains the proof label, and
can comment with already-hosted screenshot links for an exact head.
"""

import hashlib
import json
import os
import re
import subprocess
import threading

from .screenshot_proof import _is_panel_ui_change


class GitHubLane:
    COPILOT_LOGINS = frozenset(
        ("copilot", "copilot-swe-agent", "copilot-swe-agent[bot]")
    )

    def __init__(
        self,
        repo,
        ledger,
        label="factory-job",
        token_env=None,
        proof_label="proof-green",
        copilot_login="copilot-swe-agent[bot]",
        base_branch="main",
        agent_assignment=None,
        protected_paths=None,
        runner=None,
        score_store=None,
        lane_name="copilot-agent",
        test_manifest_check=None,
    ):
        self._repo = repo
        self._ledger = ledger
        self._label = label
        self._token_env = token_env
        self._proof_label = proof_label
        self._copilot_login = copilot_login
        self._base_branch = base_branch
        self._agent_assignment = agent_assignment
        self._protected_paths = tuple(protected_paths or ())
        self._runner = runner
        self._score_store = score_store
        self._lane_name = lane_name
        self._test_manifest_check = test_manifest_check
        self._full_texts = {}
        self._seen_issue_numbers = set()
        self._created_markers = set()
        self._attempted_markers = set()
        self._assignment_attempts = set()
        self._proof_heads = {}
        self._issue_lock = threading.Lock()

    def _environment(self):
        if not self._token_env:
            return None
        token = os.environ.get(self._token_env, "")
        if not token:
            raise RuntimeError("GitHub lane waiting for token")
        env = os.environ.copy()
        env["GH_TOKEN"] = token
        return env

    def _run(self, args, timeout=30, input_text=None):
        try:
            runner = self._runner or subprocess.run
            return runner(
                ["gh"] + list(args),
                capture_output=True,
                text=True,
                timeout=timeout,
                env=self._environment(),
                input=input_text,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        except RuntimeError:
            return None

    def _json(self, args, input_text=None):
        out = self._run(args, input_text=input_text)
        if out is None or out.returncode != 0:
            return None
        try:
            value = json.loads(out.stdout or "null")
        except (json.JSONDecodeError, TypeError):
            return None
        return value

    def _record(self, job_id, state, detail=""):
        if self._ledger is not None:
            self._ledger.record(job_id, state, detail)

    def _save_full_text(self, job_id, text):
        """H8: keep the complete request before any shortened copy is made.

        The GitHub-facing copies are shortened to 6000 chars; the full text
        is saved here first (and its length and hash journalled), so the
        ending of a long request is never lost.
        """
        if not isinstance(text, str) or len(text) <= 6000:
            return
        self._full_texts[str(job_id)] = text
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        self._record(job_id, "request-saved", "chars=%d sha256=%s" % (len(text), digest))

    def full_text(self, job_id):
        """The saved complete request text for a job, or None if never shortened."""
        return self._full_texts.get(str(job_id))

    def _durable_recorded(self, job_id, state, detail=None):
        if self._ledger is None:
            return False
        entries = getattr(self._ledger, "entries", None)
        if not callable(entries):
            return False
        try:
            records = entries(str(job_id))
        except (OSError, TypeError, ValueError, json.JSONDecodeError):
            return False
        if not isinstance(records, list):
            return False
        return any(
            isinstance(item, dict)
            and item.get("state") == state
            and (detail is None or item.get("detail") == detail)
            for item in records
        )

    def _durable_journal_available(self):
        return (
            self._ledger is not None
            and callable(getattr(self._ledger, "record", None))
            and callable(getattr(self._ledger, "entries", None))
        )

    @classmethod
    def _is_copilot_assignee(cls, assignees):
        if not isinstance(assignees, list):
            return False
        logins = {
            item.get("login")
            for item in assignees
            if isinstance(item, dict)
            and isinstance(item.get("login"), str)
        }
        return bool(logins & cls.COPILOT_LOGINS)

    @staticmethod
    def _issue_number(issue):
        value = issue.get("number") if isinstance(issue, dict) else None
        if isinstance(value, bool):
            return None
        if isinstance(value, int) and value > 0:
            return value
        if isinstance(value, str) and value.isdigit() and int(value) > 0:
            return int(value)
        return None

    def fetch_jobs(self, limit=5):
        """Return each open, labeled, Copilot-assigned issue at most once."""
        try:
            limit = max(0, min(int(limit), 100))
        except (TypeError, ValueError):
            return []
        issues = self._json(
            [
                "issue",
                "list",
                "-R",
                self._repo,
                "--label",
                self._label,
                "--state",
                "open",
                "--limit",
                str(limit),
                "--json",
                "number,title,body,url,assignees",
            ]
        )
        if not isinstance(issues, list):
            self._record("github", "error", "GitHub issue listing failed")
            return []

        jobs = []
        for issue in issues:
            number = self._issue_number(issue)
            if (
                number is None
                or number in self._seen_issue_numbers
            ):
                continue
            self._seen_issue_numbers.add(number)
            self._save_full_text("issue-%d" % number, str(issue.get("body") or ""))
            jobs.append(
                {
                    "id": "issue-%d" % number,
                    "text": str(issue.get("body") or "")[:6000],
                    "title": str(issue.get("title") or ""),
                    "number": number,
                    "url": str(issue.get("url") or ""),
                    "target": "copilot",
                    "origin": "github",
                    "assigned_to_copilot": self._is_copilot_assignee(
                        issue.get("assignees")
                    ),
                }
            )
        return jobs

    def assign_issue(self, issue):
        """Assign an existing issue to Copilot with explicit agent metadata."""
        number = (
            self._issue_number(issue)
            if isinstance(issue, dict)
            else self._issue_number({"number": issue})
        )
        if number is None:
            return {"status": "refused", "reason": "missing-issue"}
        existing = self._load_issue(number)
        if existing is None:
            return {"status": "refused", "reason": "missing-issue"}
        if self._is_copilot_assignee(existing.get("assignees")):
            return {"status": "assigned", "number": number, "duplicate": True}
        inflight = self._copilot_inflight_issues()
        if inflight is None:
            return {"status": "refused", "number": number, "reason": "inflight-unknown"}
        if any(item != number for item in inflight):
            return {"status": "blocked", "number": number, "reason": "lane-busy"}
        job_id = "issue-%s" % number
        if (
            not self._durable_journal_available()
            or number in self._assignment_attempts
            or self._durable_recorded(job_id, "copilot-assign-attempted")
        ):
            return {
                "status": "blocked",
                "number": number,
                "reason": "assignment-outcome-unknown",
            }
        assignment = self._agent_assignment_body()
        if assignment is None:
            return {"status": "refused", "reason": "missing-agent-assignment"}
        body = {
            "assignees": [self._copilot_login],
            "agent_assignment": assignment,
        }
        self._assignment_attempts.add(number)
        self._record(
            job_id,
            "copilot-assign-attempted",
            "REST assignment submitted",
        )
        out = self._run(
            [
                "api",
                "--method",
                "PATCH",
                "repos/%s/issues/%s" % (self._repo, number),
                "--input",
                "-",
            ],
            input_text=json.dumps(body, separators=(",", ":")),
        )
        if out is None or out.returncode != 0:
            return {"status": "blocked", "number": number, "reason": "assign-failed"}
        self._record(job_id, "copilot-assigned", "Copilot assigned")
        return {"status": "assigned", "number": number, "duplicate": False}

    def _agent_assignment_body(self):
        if self._agent_assignment is not None:
            assignment = self._agent_assignment
        else:
            assignment = {
                "target_repo": self._repo,
                "base_branch": self._base_branch,
            }
        if not isinstance(assignment, dict):
            return None
        if assignment.get("target_repo") != self._repo:
            return None
        if not isinstance(assignment.get("base_branch"), str):
            return None
        return dict(assignment)

    @staticmethod
    def _job_marker(job):
        job_id = str(job.get("id", ""))
        digest = hashlib.sha256(job_id.encode("utf-8")).hexdigest()
        return "<!-- factory-job-id:%s -->" % digest

    def create_job_issue(self, job, assign=True):
        """Create one labeled issue, optionally deferring Copilot assignment.

        Reconciliation is based on the stable marker in the body, never on a
        title.  Multiple matches are refused rather than guessed.
        """
        with self._issue_lock:
            return self._create_job_issue_locked(job, assign)

    def _create_job_issue_locked(self, job, assign=True):
        if not isinstance(job, dict) or not str(job.get("id", "")):
            return None
        marker = self._job_marker(job)
        self._save_full_text(job["id"], str(job.get("text") or ""))
        expected_title = "Factory: " + str(job.get("title") or job["id"])[:180]
        expected_body = "%s\n\n%s" % (
            marker,
            str(job.get("text") or "")[:6000],
        )
        files = job.get("files")
        if isinstance(files, list) and files and all(
            isinstance(path, str) and path.strip() and "\n" not in path and "\r" not in path
            for path in files
        ):
            expected_body += "\n\nFiles: " + ", ".join(files)
        acceptance = job.get("acceptance_test")
        if (isinstance(acceptance, str) and acceptance.strip()
                and "\n" not in acceptance and "\r" not in acceptance):
            expected_body += "\n\nAcceptance test: " + acceptance
        inflight = self._copilot_inflight_issues(marker)
        if inflight is None:
            self._record(str(job["id"]), "issue-blocked", "inflight reconciliation unavailable")
            return None
        if inflight:
            self._record(str(job["id"]), "issue-blocked", "Copilot lane already in flight")
            return None
        if marker in self._created_markers:
            issues = self._find_marker_issues(
                marker,
                expected_title=expected_title,
                expected_body=expected_body,
            )
            if issues is None or len(issues) != 1:
                return None
            if assign and not self._is_copilot_assignee(issues[0].get("assignees")):
                if self.assign_issue(issues[0]).get("status") != "assigned":
                    return None
            result = self._issue_result(issues[0], duplicate=True)
            result["id"] = str(job["id"])
            if not assign and not self._is_copilot_assignee(issues[0].get("assignees")):
                result["assigned_to"] = None
            return result

        issues = self._json(
            [
                "issue",
                "list",
                "-R",
                self._repo,
                "--label",
                self._label,
                "--state",
                "all",
                "--limit",
                "100",
                "--json",
                "number,title,body,url,state,assignees",
            ]
        )
        if not isinstance(issues, list):
            self._record(str(job["id"]), "issue-failed", "GitHub issue lookup failed")
            return None
        if len(issues) >= 100:
            self._record(
                str(job["id"]),
                "issue-ambiguous",
                "issue reconciliation saturated",
            )
            return None
        matches = [
            item
            for item in issues
            if isinstance(item, dict) and marker in str(item.get("body") or "")
        ]
        if len(matches) > 1:
            self._record(
                str(job["id"]),
                "issue-ambiguous",
                "multiple matching GitHub issues",
            )
            return None
        if matches:
            issue = matches[0]
            if not self._issue_payload_matches(
                issue,
                expected_title,
                expected_body,
            ):
                self._record(
                    str(job["id"]),
                    "issue-ambiguous",
                    "marker reused with conflicting issue content",
                )
                return None
            number = self._issue_number(issue)
            if number is None or issue.get("state", "").upper() == "CLOSED":
                return None
            if assign and not self._is_copilot_assignee(issue.get("assignees")):
                assigned = self.assign_issue(issue)
                if assigned.get("status") != "assigned":
                    return None
            self._created_markers.add(marker)
            result = self._issue_result(issue, duplicate=True)
            if not assign and not self._is_copilot_assignee(issue.get("assignees")):
                result["assigned_to"] = None
            return result
        if (
            marker in self._attempted_markers
            or self._durable_recorded(
                str(job["id"]),
                "github-issue-attempted",
                marker,
            )
        ):
            self._record(
                str(job["id"]),
                "issue-blocked",
                "previous create outcome is still unknown",
            )
            return None
        if not self._durable_journal_available():
            self._record(
                str(job["id"]),
                "issue-blocked",
                "durable idempotency journal unavailable",
            )
            return None

        create_body = {
            "title": expected_title,
            "body": expected_body,
            "labels": [self._label],
        }
        if assign:
            assignment = self._agent_assignment_body()
            if assignment is None:
                return None
            create_body["assignees"] = [self._copilot_login]
            create_body["agent_assignment"] = assignment
        self._attempted_markers.add(marker)
        self._record(
            str(job["id"]),
            "github-issue-attempted",
            marker,
        )
        out = self._json(
            [
                "api",
                "--method",
                "POST",
                "repos/%s/issues" % self._repo,
                "--input",
                "-",
            ],
            input_text=json.dumps(create_body, separators=(",", ":")),
        )
        if not isinstance(out, dict):
            self._record(str(job["id"]), "issue-failed", "GitHub issue creation failed")
            return None
        url = str(out.get("html_url") or out.get("url") or "")
        number = self._issue_number(out)
        if number is None:
            return None
        self._created_markers.add(marker)
        result = {
            "id": str(job["id"]),
            "number": number,
            "url": url,
            "duplicate": False,
            "assigned_to": self._copilot_login if assign else None,
        }
        self._record(str(job["id"]), "issue-created", "GitHub issue created")
        return result

    @staticmethod
    def _issue_payload_matches(issue, expected_title, expected_body):
        return (
            isinstance(issue, dict)
            and str(issue.get("title") or "") == expected_title
            and str(issue.get("body") or "") == expected_body
        )

    def _find_marker_issues(
        self,
        marker,
        expected_title=None,
        expected_body=None,
    ):
        issues = self._json(
            [
                "issue",
                "list",
                "-R",
                self._repo,
                "--label",
                self._label,
                "--state",
                "all",
                "--limit",
                "100",
                "--json",
                "number,title,body,url,state,assignees",
            ]
        )
        if not isinstance(issues, list) or len(issues) >= 100:
            return None
        matches = [
            item
            for item in issues
            if isinstance(item, dict) and marker in str(item.get("body") or "")
        ]
        if expected_title is None and expected_body is None:
            return matches
        return (
            matches
            if len(matches) == 1
            and self._issue_payload_matches(
                matches[0],
                expected_title,
                expected_body,
            )
            else []
        )

    def _copilot_inflight_issues(self, own_marker=None):
        issues = self._json(
            [
                "issue",
                "list",
                "-R",
                self._repo,
                "--state",
                "open",
                "--limit",
                "100",
                "--json",
                "number,assignees,body",
            ]
        )
        if not isinstance(issues, list) or len(issues) >= 100:
            return None
        return [
            self._issue_number(issue)
            for issue in issues
            if self._issue_number(issue) is not None
            and self._is_copilot_assignee(issue.get("assignees"))
            and (
                own_marker is None
                or own_marker not in str(issue.get("body") or "")
            )
        ]

    def _issue_result(self, issue, duplicate):
        return {
            "id": str(issue.get("id") or issue.get("number")),
            "number": self._issue_number(issue),
            "url": str(issue.get("url") or ""),
            "duplicate": duplicate,
            "assigned_to": self._copilot_login,
        }

    def get_pull_request(self, repo, number):
        """ReviewChain adapter read; returns only explicitly requested fields."""
        if repo != self._repo:
            return None
        return self._json(
            [
                "pr",
                "view",
                str(number),
                "-R",
                repo,
                "--json",
                (
                    "number,url,state,isDraft,body,headRefOid,labels,comments,"
                    "commits,reviews"
                ),
            ]
        )

    def create_comment(self, repo, number, body):
        """Post and re-read a PR comment before allowing review-chain labels."""
        if repo != self._repo or not isinstance(body, str):
            return None
        posted = self._json(
            [
                "api",
                "--method",
                "POST",
                "repos/%s/issues/%s/comments" % (repo, number),
                "--input",
                "-",
            ],
            input_text=json.dumps({"body": body}, separators=(",", ":")),
        )
        if not isinstance(posted, dict):
            return None
        comment_id = posted.get("id")
        if not isinstance(comment_id, int) or comment_id <= 0:
            return None
        confirmed = self._json(
            ["api", "repos/%s/issues/comments/%s" % (repo, comment_id)]
        )
        if not isinstance(confirmed, dict) or confirmed.get("id") != comment_id:
            return None
        author = confirmed.get("user")
        if (
            confirmed.get("body") != body
            or not isinstance(author, dict)
            or not isinstance(author.get("login"), str)
        ):
            return None
        return {
            "id": str(comment_id),
            "author": {"login": author["login"]},
            "created_at": confirmed.get("created_at"),
            "updatedAt": confirmed.get("updated_at"),
            "body": confirmed.get("body"),
            "url": confirmed.get("html_url") or confirmed.get("url"),
        }

    def add_label(self, repo, number, label):
        if repo != self._repo:
            return False
        out = self._run(
            [
                "api",
                "--method",
                "POST",
                "repos/%s/issues/%s/labels" % (repo, number),
                "--input",
                "-",
            ],
            input_text=json.dumps({"labels": [str(label)]}, separators=(",", ":")),
        )
        return out is not None and out.returncode == 0

    def remove_label(self, repo, number, label):
        if repo != self._repo:
            return False
        from urllib.parse import quote

        out = self._run(
            [
                "api",
                "--method",
                "DELETE",
                "repos/%s/issues/%s/labels/%s"
                % (repo, number, quote(str(label), safe="")),
            ]
        )
        return out is not None and out.returncode in (0, 204)

    @staticmethod
    def _number_from_issue_url(url):
        parts = str(url).rstrip("/").split("/")
        if len(parts) < 3 or parts[-2] != "issues" or not parts[-1].isdigit():
            return None
        return int(parts[-1])

    def _load_issue(self, number):
        issue = self._json(
            [
                "issue",
                "view",
                str(number),
                "-R",
                self._repo,
                "--json",
                "number,state,assignees,labels,url,closedByPullRequestsReferences",
            ]
        )
        return issue if isinstance(issue, dict) else None

    def _load_associated_draft_pr(self, issue):
        refs = issue.get("closedByPullRequestsReferences")
        if not isinstance(refs, list) or not refs:
            return None, "missing"
        candidates = []
        for ref in refs:
            number = self._issue_number(ref)
            if number is not None:
                candidates.append(number)
        if not candidates or len(set(candidates)) != len(candidates):
            return None, "ambiguous"

        associated = []
        issue_number = self._issue_number(issue)
        for number in candidates:
            pr = self._json(
                [
                    "pr",
                    "view",
                    str(number),
                    "-R",
                    self._repo,
                    "--json",
                    (
                        "number,url,isDraft,state,headRefName,headRefOid,"
                        "baseRefOid,mergedAt,mergeCommit,closingIssuesReferences,"
                        "labels,author,headRepository,headRepositoryOwner"
                    ),
                ]
            )
            if not isinstance(pr, dict):
                return None, "ambiguous"
            closing = pr.get("closingIssuesReferences")
            explicit = (
                isinstance(closing, list)
                and any(
                    isinstance(item, dict)
                    and self._issue_number(item) == issue_number
                    for item in closing
                )
            )
            if not explicit:
                return None, "ambiguous"
            associated.append(pr)
        if len(associated) != 1:
            return None, "ambiguous"
        pr = associated[0]
        if pr.get("state") != "OPEN":
            return pr, "closed"
        if pr.get("isDraft") is not True:
            return pr, "not-draft"
        return pr, "ok"

    @staticmethod
    def _head_oid(pr):
        value = pr.get("headRefOid") if isinstance(pr, dict) else None
        return value if isinstance(value, str) and value else None

    def _terminal_outcome(self, issue, job_id, kind):
        if self._score_store is None or not isinstance(issue, dict):
            return None
        kind = {"text": "chat"}.get(kind, kind)
        if kind not in {"chat", "code", "scrape", "health", "control", "report"}:
            kind = "code"
        issue_number = self._issue_number(issue)
        pr, association = self._load_associated_draft_pr(issue)
        if pr is None or association != "closed":
            return None
        pr_number = self._issue_number(pr)
        if pr_number is None:
            return None
        trusted, reason = self._trusted_copilot_pr(pr)
        if not trusted:
            return {"status": "blocked", "reason": reason}
        merged = (pr.get("state") == "MERGED" or bool(pr.get("mergedAt"))
                  or bool((pr.get("mergeCommit") or {}).get("oid")))
        if merged:
            baseline = self._score_store.baseline(
                self._lane_name, kind, "%s#pr-%s" % (self._repo, pr_number),
            )
            if baseline is None:
                return {"status": "blocked", "reason": "missing-proof-baseline"}
            outcome = "merged_as_is" if self._head_oid(pr) == baseline else "merged_after_changes"
        else:
            outcome = "closed"
        score = self._score_store.record(
            self._lane_name, kind, outcome,
            "%s#pr-%s" % (self._repo, pr_number),
        )
        self._record(job_id, "merge-ready-" + outcome, "score=%.4f" % score["score"])
        return {
            "status": "terminal",
            "outcome": outcome,
            "score": score["score"],
            "pull_request": str(pr.get("url") or ""),
        }

    def _trusted_copilot_pr(self, pr):
        if not isinstance(pr, dict):
            return False, "missing"
        author = pr.get("author")
        login = (
            author.get("login")
            if isinstance(author, dict)
            and isinstance(author.get("login"), str)
            else ""
        )
        if login.lower() != self._copilot_login.lower():
            return False, "untrusted-author"
        branch = pr.get("headRefName")
        if not isinstance(branch, str) or not branch.startswith("copilot/"):
            return False, "untrusted-head-branch"
        repository = pr.get("headRepository")
        if not isinstance(repository, dict):
            return False, "missing-head-repository"
        name_with_owner = repository.get("nameWithOwner")
        if (
            not isinstance(name_with_owner, str)
            or name_with_owner.lower() != self._repo.lower()
        ):
            return False, "foreign-head-repository"
        return True, "ok"

    def _trusted_phone_pr(self, pr, issue_number):
        if not isinstance(pr, dict):
            return False, "missing"
        branch = pr.get("headRefName")
        if branch not in ("deepseek/%d" % issue_number, "codex/issue-%d" % issue_number):
            return False, "untrusted-head-branch"
        repo = pr.get("headRepository") or {}
        if (not isinstance(repo, dict)
                or str(repo.get("nameWithOwner") or "").lower() != self._repo.lower()):
            return False, "foreign-head-repository"
        return True, "ok"

    def reconcile_phone_pr(self, job, pr_number, issue_number, review_helper=None):
        if (type(pr_number) is not int or pr_number < 1
                or type(issue_number) is not int or issue_number < 1):
            return {"status": "blocked", "reason": "invalid-reference"}
        pr = self._json([
            "pr", "view", str(pr_number), "-R", self._repo, "--json",
            "number,url,isDraft,state,headRefName,headRefOid,labels,author,"
            "headRepository,headRepositoryOwner",
        ])
        if not isinstance(pr, dict) or self._issue_number(pr) != pr_number:
            return {"status": "waiting", "reason": "missing-pr"}
        if pr.get("state") != "OPEN" or pr.get("isDraft") is not True:
            self._set_proof_label(pr, False)
            return {"status": "blocked", "reason": "not-draft"}
        trusted = lambda value: self._trusted_phone_pr(value, issue_number)
        if not trusted(pr)[0]:
            self._set_proof_label(pr, False)
            return {"status": "blocked", "reason": "untrusted-phone-pr"}
        return self._reconcile_pr(job["id"], issue_number, pr, trusted, review_helper, job=job)

    def _checks_for_head(self, head_oid):
        status = self._json(
            ["api", "repos/%s/commits/%s/status" % (self._repo, head_oid)]
        )
        runs = []
        total_count = None
        for page in range(1, 11):
            checks = self._json(
                [
                    "api",
                    (
                        "repos/%s/commits/%s/check-runs?per_page=100&page=%s"
                        % (self._repo, head_oid, page)
                    ),
                ]
            )
            if not isinstance(checks, dict):
                return False, "missing"
            batch = checks.get("check_runs")
            count = checks.get("total_count")
            if (
                not isinstance(batch, list)
                or not isinstance(count, int)
                or count < 0
                or (total_count is not None and count != total_count)
            ):
                return False, "missing"
            total_count = count
            runs.extend(batch)
            if len(runs) >= total_count:
                break
            if len(batch) != 100 or page == 10:
                return False, "incomplete"
        if not isinstance(status, dict):
            return False, "missing"
        statuses = status.get("statuses")
        if (
            not isinstance(statuses, list)
            or total_count is None
            or len(runs) != total_count
        ):
            return False, "missing"
        if status.get("sha") not in (None, head_oid):
            return False, "stale"

        factory = [
            item
            for item in statuses
            if isinstance(item, dict) and item.get("context") == "Factory"
        ]
        tests = [
            item
            for item in runs
            if isinstance(item, dict) and item.get("name") == "Tests"
        ]
        if len(factory) != 1 or len(tests) != 1:
            return False, "ambiguous" if factory or tests else "missing"
        status_green = (
            factory[0].get("state") == "success"
            and factory[0].get("sha", head_oid) == head_oid
            and self._github_actions_actor(factory[0].get("creator"))
        )
        test_green = (
            tests[0].get("head_sha") == head_oid
            and tests[0].get("status") == "completed"
            and tests[0].get("conclusion") == "success"
            and self._github_actions_app(tests[0].get("app"))
        )
        return status_green and test_green, "green" if status_green and test_green else "red"

    @staticmethod
    def _github_actions_actor(actor):
        if not isinstance(actor, dict):
            return False
        login = str(actor.get("login") or "").lower()
        return login in ("github-actions[bot]", "github-actions")

    @staticmethod
    def _github_actions_app(app):
        if not isinstance(app, dict):
            return False
        return str(app.get("slug") or "").lower() == "github-actions"

    def _changed_file_names(self, pr):
        number = self._issue_number(pr)
        if number is None:
            return None, "missing"
        pages = []
        for page in range(1, 11):
            batch = self._json(
                [
                    "api",
                    (
                        "repos/%s/pulls/%s/files?per_page=100&page=%s"
                        % (self._repo, number, page)
                    ),
                ]
            )
            if not isinstance(batch, list):
                return None, "missing"
            pages.extend(batch)
            if len(batch) < 100:
                break
            if page == 10:
                return None, "incomplete"
        if not pages:
            return None, "missing"
        if any(
            not isinstance(item, dict)
            or not isinstance(item.get("filename"), str)
            or item.get("status") not in (
                "added",
                "removed",
                "modified",
                "renamed",
                "copied",
                "changed",
                "unchanged",
            )
            for item in pages
        ):
            return None, "ambiguous"
        if any(
            item.get("status") == "renamed"
            and not isinstance(item.get("previous_filename"), str)
            for item in pages
        ):
            return None, "ambiguous"
        names = [
            name
            for item in pages
            for name in (item["filename"], item.get("previous_filename"))
            if isinstance(name, str)
        ]
        return names, "ok"

    def _changed_files_are_allowed(self, pr):
        names, reason = self._changed_file_names(pr)
        if names is None:
            return False, reason
        for protected in self._protected_paths:
            prefix = str(protected).rstrip("/")
            if any(
                name == prefix or name.startswith(prefix + "/")
                for name in names
            ):
                return False, "protected-path"
        return True, "ok"

    @staticmethod
    def _has_label(issue, label):
        labels = issue.get("labels")
        return isinstance(labels, list) and any(
            isinstance(item, dict) and item.get("name") == label
            or isinstance(item, str) and item == label
            for item in labels
        )

    def _set_proof_label(self, pr, enabled):
        present = self._has_label(pr, self._proof_label)
        number = self._issue_number(pr)
        if number is None or present == enabled:
            return present == enabled
        out = self._run(
            [
                "pr",
                "edit",
                str(number),
                "-R",
                self._repo,
                "--add-label" if enabled else "--remove-label",
                self._proof_label,
            ]
        )
        return out is not None and out.returncode == 0

    def reconcile_job(self, job, review_helper=None, _screenshot_supplied=False):
        """Reconcile one intake issue to an observed Copilot draft PR.

        ``review_helper`` is a callable supplied by the server's separate
        review component.  It receives the trusted PR summary only after both
        required checks are green at the current exact head.
        """
        if isinstance(job, dict):
            number = self._issue_number({"number": job.get("number")})
            job_id = str(job.get("id") or ("issue-%s" % number))
        else:
            number = self._issue_number({"number": job})
            job_id = "issue-%s" % number
        if number is None:
            return {"status": "refused", "reason": "missing-issue"}
        issue = self._load_issue(number)
        if issue is None:
            return {"status": "refused", "reason": "missing-issue"}
        kind = str(job.get("kind") or "code") if isinstance(job, dict) else "code"
        terminal = self._terminal_outcome(issue, job_id, kind)
        if terminal is not None:
            return terminal
        if issue.get("state") != "OPEN":
            return {"status": "refused", "reason": "closed-issue"}
        if not self._is_copilot_assignee(issue.get("assignees")):
            return {"status": "refused", "reason": "unassigned-issue"}

        pr, association = self._load_associated_draft_pr(issue)
        if pr is None:
            return {"status": "waiting", "reason": association}
        if association != "ok":
            self._set_proof_label(pr, False)
            return {"status": "blocked", "reason": association}
        trusted, trust_reason = self._trusted_copilot_pr(pr)
        if not trusted:
            self._set_proof_label(pr, False)
            return {"status": "blocked", "reason": trust_reason}

        outcome = self._reconcile_pr(
            job_id, number, pr, self._trusted_copilot_pr, review_helper, kind=kind,
            job=job if isinstance(job, dict) else None,
        )
        if outcome.get("status") != "proof-green" or _screenshot_supplied:
            return outcome
        names, reason = self._changed_file_names(pr)
        if names is None:
            outcome["screenshot_proof"] = {
                "status": "blocked", "reason": "changed-files-" + reason,
            }
        elif _is_panel_ui_change(names):
            attachment = self._attach_screenshot_skip(
                number, self._issue_number(pr), outcome["head"]
            )
            outcome["screenshot_proof"] = {
                "status": "skipped",
                "reason": "sandbox-snapshots-unavailable",
                "linked_to_pull_request": attachment["status"] == "attached",
                "attachment_status": attachment,
            }
        return outcome

    def _reconcile_pr(
        self, job_id, number, pr, trusted_pr, review_helper, kind="code", job=None,
    ):
        kind = {"text": "chat"}.get(kind, kind)
        if kind not in {"chat", "code", "scrape", "health", "control", "report"}:
            kind = "code"
        head_oid = self._head_oid(pr)
        if head_oid is None:
            self._set_proof_label(pr, False)
            return {"status": "refused", "reason": "missing-head"}
        previous = self._proof_heads.get(number)
        if previous is not None and previous != head_oid:
            self._set_proof_label(pr, False)
        self._proof_heads[number] = head_oid

        green, reason = self._checks_for_head(head_oid)
        if not green:
            self._set_proof_label(pr, False)
            self._record(job_id, "proof-revoked", "Current exact head is not trusted green")
            return {
                "status": "blocked",
                "reason": reason,
                "head": head_oid,
                "pull_request": str(pr.get("url") or ""),
            }
        allowed, protection_reason = self._changed_files_are_allowed(pr)
        if not allowed:
            self._set_proof_label(pr, False)
            return {
                "status": "blocked",
                "reason": protection_reason,
                "head": head_oid,
                "pull_request": str(pr.get("url") or ""),
            }

        if self._test_manifest_check is not None:
            try:
                manifest = self._test_manifest_check(
                    job if isinstance(job, dict) else {"id": job_id},
                    dict(pr),
                )
            except Exception:
                manifest = None
            if not isinstance(manifest, dict) or manifest.get("ok") is not True:
                reason = (
                    manifest.get("reason", "test manifest check failed")
                    if isinstance(manifest, dict)
                    else "test manifest check failed"
                )
                self._record(job_id, "test-manifest-blocked", reason[:160])
                self._set_proof_label(pr, False)
                return {
                    "status": "blocked",
                    "reason": "test-manifest: " + reason[:160],
                    "head": head_oid,
                    "pull_request": str(pr.get("url") or ""),
                }

        current = self._json(
            [
                "pr",
                "view",
                str(self._issue_number(pr)),
                "-R",
                self._repo,
                "--json",
                (
                    "number,isDraft,state,headRefOid,closingIssuesReferences,"
                    "headRefName,author,headRepository,headRepositoryOwner,labels"
                ),
            ]
        )
        if (
            not isinstance(current, dict)
            or current.get("state") != "OPEN"
            or current.get("isDraft") is not True
            or self._head_oid(current) != head_oid
            or not trusted_pr(current)[0]
        ):
            self._set_proof_label(current if isinstance(current, dict) else pr, False)
            return {
                "status": "blocked",
                "reason": "stale",
                "head": head_oid,
                "pull_request": str(pr.get("url") or ""),
            }
        if not self._set_proof_label(pr, True):
            return {"status": "refused", "reason": "label-update-failed"}

        summary = {
            "number": self._issue_number(pr),
            "url": str(pr.get("url") or ""),
            "head": head_oid,
            "head_ref": str(pr.get("headRefName") or ""),
            "issue": number,
            "draft": True,
        }
        final_pr = self._json(
            [
                "pr",
                "view",
                str(summary["number"]),
                "-R",
                self._repo,
                "--json",
                (
                    "number,isDraft,state,headRefOid,labels,headRefName,"
                    "author,headRepository,headRepositoryOwner"
                ),
            ]
        )
        if (
            not isinstance(final_pr, dict)
            or final_pr.get("state") != "OPEN"
            or final_pr.get("isDraft") is not True
            or self._head_oid(final_pr) != head_oid
            or not trusted_pr(final_pr)[0]
            or not self._has_label(final_pr, self._proof_label)
        ):
            self._set_proof_label(final_pr if isinstance(final_pr, dict) else pr, False)
            self._record(job_id, "proof-revoked", "Head changed while verifying proof")
            return {
                "status": "blocked",
                "reason": "stale",
                "head": head_oid,
                "pull_request": str(pr.get("url") or ""),
            }
        if self._score_store is not None:
            self._score_store.set_baseline(
                self._lane_name, kind,
                "%s#pr-%s" % (self._repo, summary["number"]), head_oid,
            )
        self._record(job_id, "proof-green", "Factory and Tests green at exact head")
        if review_helper is not None:
            if not callable(review_helper):
                return {"status": "refused", "reason": "invalid-review-helper"}
            try:
                review_result = review_helper(dict(summary))
            except Exception:
                self._record(job_id, "review-failed", "Review helper failed")
                return {
                    "status": "blocked",
                    "reason": "review-failed",
                    **summary,
                }
            if not isinstance(review_result, dict):
                return {
                    "status": "blocked",
                    "reason": "review-unconfirmed",
                    **summary,
                }
            review_status = review_result.get("status")
            if review_status == "requested":
                self._record(
                    job_id,
                    "review-requested",
                    "Separate review request confirmed",
                )
            elif review_status in (
                "waiting",
                "reviewed_pass",
                "reviewed_fail",
                "owner_notified",
                "not_open",
                "stopped",
            ):
                self._record(job_id, "review-" + review_status, review_status)
            else:
                self._record(
                    job_id,
                    "review-unconfirmed",
                    "Review helper did not confirm progress",
                )
                return {
                    "status": "blocked",
                    "reason": "review-unconfirmed",
                    **summary,
                    "review": review_result,
                }
            return {
                "status": "proof-green",
                **summary,
                "review": review_result,
            }
        return {"status": "proof-green", **summary}

    def _observed_copilot_draft(self, number, head):
        issue = self._load_issue(number)
        if (
            not isinstance(issue, dict)
            or self._issue_number(issue) != number
            or issue.get("state") != "OPEN"
            or not self._is_copilot_assignee(issue.get("assignees"))
        ):
            return None
        pr, association = self._load_associated_draft_pr(issue)
        if (
            association != "ok"
            or self._issue_number(pr) != self._issue_number(
                issue["closedByPullRequestsReferences"][0]
            )
            or not self._trusted_copilot_pr(pr)[0]
            or self._head_oid(pr) != head
        ):
            return None
        return pr

    def _attach_screenshot_skip(self, issue_number, pr_number, head):
        if not isinstance(head, str) or not re.fullmatch(r"[0-9a-fA-F]{7,64}", head):
            return {"status": "blocked", "reason": "invalid-head"}

        def current():
            pr = self._observed_copilot_draft(issue_number, head)
            return pr is not None and self._issue_number(pr) == pr_number

        if not current():
            return {"status": "blocked", "reason": "stale-or-unassociated"}
        body = (
            "Screenshot proof skipped for head `%s`: "
            "sandbox-snapshots-unavailable."
        ) % head
        found = False
        for page in range(1, 11):
            comments = self._json([
                "api", "repos/%s/issues/%s/comments?per_page=100&page=%s"
                % (self._repo, pr_number, page),
            ])
            if not isinstance(comments, list) or any(
                not isinstance(comment, dict) for comment in comments
            ):
                return {"status": "blocked", "reason": "comments-unavailable"}
            if any(comment.get("body") == body for comment in comments):
                found = True
                break
            if len(comments) < 100:
                break
            if page == 10:
                return {"status": "blocked", "reason": "comments-incomplete"}
        pr = self._observed_copilot_draft(issue_number, head)
        if pr is None or self._issue_number(pr) != pr_number:
            return {"status": "blocked", "reason": "stale-or-unassociated"}
        if not self._checks_for_head(head)[0] or not self._changed_files_are_allowed(pr)[0]:
            return {"status": "blocked", "reason": "proof-not-green"}
        if not current():
            return {"status": "blocked", "reason": "stale-or-unassociated"}
        if not found and self.create_comment(self._repo, pr_number, body) is None:
            return {"status": "blocked", "reason": "comment-unconfirmed"}
        if not current():
            return {"status": "blocked", "reason": "stale-after-comment"}
        return {"status": "attached"}

    def attach_screenshot_proof(self, job, proof):
        """Attach already-hosted GitHub user attachments to an observed draft.

        Uploading is deliberately separate: the lane has no image upload
        endpoint. The links must be supplied by a trusted proof producer.
        """
        if not isinstance(job, dict) or not isinstance(proof, dict):
            return {"status": "refused", "reason": "invalid-proof"}
        number = self._issue_number({"number": job.get("number")})
        head = proof.get("head")
        links = proof.get("links")
        if (
            number is None
            or proof.get("status") != "captured"
            or proof.get("files") != ["ui-before.png", "ui-after.png"]
            or not isinstance(head, str)
            or not re.fullmatch(r"[0-9a-fA-F]{7,64}", head)
            or not isinstance(links, list)
            or len(links) != 2
            or any(
                not isinstance(link, str)
                or not re.fullmatch(
                    r"https://github\.com/user-attachments/assets/"
                    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
                    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}",
                    link,
                )
                for link in links
            )
            or links[0] == links[1]
        ):
            return {"status": "refused", "reason": "invalid-proof"}

        def observed():
            return self._observed_copilot_draft(number, head)

        pr = observed()
        if pr is None:
            return {"status": "blocked", "reason": "stale-or-unassociated"}
        if not self._checks_for_head(head)[0] or not self._changed_files_are_allowed(pr)[0]:
            return {"status": "blocked", "reason": "proof-not-green"}
        current = observed()
        if current is None or self._issue_number(current) != self._issue_number(pr):
            return {"status": "blocked", "reason": "stale-or-unassociated"}

        body = (
            "Screenshot proof supplied for head `%s`:\n\n"
            "- [Before](%s)\n- [After](%s)"
        ) % (head, links[0], links[1])
        comment = self.create_comment(self._repo, self._issue_number(pr), body)
        if comment is None:
            return {"status": "blocked", "reason": "comment-unconfirmed"}
        current = observed()
        if current is None or self._issue_number(current) != self._issue_number(pr):
            return {"status": "blocked", "reason": "stale-after-comment"}
        return {"status": "attached", "comment": comment.get("url")}

    def open_draft_pr(self, job, result, head_branch):
        """Compatibility shim: observe a trusted draft PR; never create one.

        A locally mocked ``result`` is intentionally not accepted as proof.
        """
        if not isinstance(result, dict) or not result.get("proof", {}).get("ok"):
            return None
        screenshot = result.get("screenshot_proof")
        outcome = self.reconcile_job(
            job,
            _screenshot_supplied=(
                isinstance(screenshot, dict)
                and screenshot.get("status") == "captured"
            ),
        )
        if outcome.get("status") != "proof-green":
            return None
        if head_branch and outcome.get("head_ref") not in (None, head_branch):
            return None
        if isinstance(screenshot, dict) and screenshot.get("status") == "captured":
            attachment = self.attach_screenshot_proof(job, screenshot)
            screenshot["linked_to_pull_request"] = attachment["status"] == "attached"
            screenshot["attachment_status"] = attachment
        return outcome.get("url") or None
