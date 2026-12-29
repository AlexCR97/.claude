"""Findings previewed and posted on a pull request, through `review post`."""

import json

import pytest

PULL_URL = "https://github.com/acme/billing-app/pull/7"
PULL = "repos/acme/billing-app/pulls/7"
REVIEWS = f"{PULL}/reviews"
REVIEWED = "a" * 40
PUSHED_LATER = "b" * 40
TARGET = "c" * 40
SUMMARY = "Two findings on the ledger lookup."


def finding(**parts):
    return {
        "file": "src/ledger.py",
        "line": 11,
        "end_line": 12,
        "severity": "high",
        "code": "python/MutableDefault",
        "text": "The default list is shared: naïve callers see each other's rows.",
        **parts,
    }


BODY = (
    "**High** `python/MutableDefault`\n\n"
    "The default list is shared: naïve callers see each other's rows."
)


@pytest.fixture
def github_pull(gh_stub):
    """A pull request whose diff holds lines 10 to 19 of src/ledger.py, with no comment on it yet."""

    def register(*, comments=(), reviews=(), files=None, **parts):
        head = parts.pop("head", REVIEWED)
        gh_stub.respond(
            PULL,
            {
                "number": 7,
                "state": "open",
                "merged": False,
                "draft": False,
                "html_url": PULL_URL,
                "title": "Cache the ledger lookup",
                "head": {"sha": head},
                "base": {"sha": TARGET},
                **parts,
            },
        )
        files = files or [
            {
                "filename": "src/ledger.py",
                "status": "modified",
                "patch": "@@ -10,8 +10,10 @@ def lookup():\n context\n+added",
            }
        ]
        gh_stub.respond(f"{PULL}/files?per_page=100", files)
        gh_stub.respond(f"{PULL}/comments", list(comments))
        gh_stub.respond(REVIEWS, list(reviews))

    return register


@pytest.fixture
def post(run_cli, tmp_path):
    def run(*findings, url=PULL_URL, dry_run=False, code=0, **parts):
        body = tmp_path / "findings.json"
        body.write_text(
            json.dumps(
                {
                    "commit": REVIEWED,
                    "summary": SUMMARY,
                    "findings": list(findings),
                    **parts,
                }
            ),
            encoding="utf-8",
        )
        flags = ["--dry-run"] if dry_run else []
        result = run_cli(
            "review", "post", "--pr", url, "--body-file", str(body), *flags
        )
        assert result.code == code, result.err
        return result

    return run


def test_a_preview_prints_what_it_would_post_and_sends_nothing(
    github_pull, gh_stub, post
):
    github_pull(
        head=PUSHED_LATER,
        comments=[
            {
                "id": 31,
                "html_url": f"{PULL_URL}#discussion_r31",
                "user": {"login": "robin"},
                "path": "src/ledger.py",
                "line": 14,
                "body": "Is this ever empty?",
            }
        ],
    )
    gh_stub.respond(
        f"repos/acme/billing-app/compare/{TARGET}...{REVIEWED}",
        {"files": [{"filename": "src/ledger.py", "patch": "@@ -10,8 +10,10 @@"}]},
    )

    report = post(finding(), dry_run=True).json

    assert report["pull"] == {
        "url": PULL_URL,
        "title": "Cache the ledger lookup",
        "state": "open",
        "head": PUSHED_LATER,
    }
    assert report["head_moved"] is True
    assert [write["body"] for write in report["writes"]] == [
        {
            "commit_id": REVIEWED,
            "event": "COMMENT",
            "body": SUMMARY,
            "comments": [
                {
                    "path": "src/ledger.py",
                    "body": BODY,
                    "line": 12,
                    "side": "RIGHT",
                    "start_line": 11,
                    "start_side": "RIGHT",
                }
            ],
        }
    ]
    assert report["comments"] == [
        {
            "id": 31,
            "url": f"{PULL_URL}#discussion_r31",
            "author": "robin",
            "file": "src/ledger.py",
            "lines": "14",
            "text": "Is this ever empty?",
        }
    ]
    assert "posted" not in report
    assert gh_stub.inputs == []


def test_posting_sends_the_one_review_the_preview_printed(github_pull, gh_stub, post):
    github_pull()
    url = f"{PULL_URL}#pullrequestreview-900"
    gh_stub.respond(f"POST {REVIEWS}", {"id": 900, "html_url": url})
    previewed = post(finding(), dry_run=True).json

    report = post(finding()).json

    (sent,) = gh_stub.inputs
    assert sent["args"][:4] == ["api", REVIEWS, "-X", "POST"]
    assert sent["input"] == previewed["writes"][0]["body"]
    assert sent["input"]["event"] == "COMMENT"
    assert sent["input"]["commit_id"] == REVIEWED
    assert report["posted"] == [{"findings": [0], "id": 900, "url": url}]


@pytest.mark.parametrize(
    ("closed", "state"),
    [
        ({"state": "closed", "merged": False}, "closed"),
        ({"state": "closed", "merged": True}, "merged"),
    ],
)
def test_nothing_is_posted_on_a_pull_request_that_is_over(
    github_pull, gh_stub, post, closed, state
):
    github_pull(**closed)

    report = post(finding(), code=4).json

    assert report["pull"]["state"] == state
    assert state in report["refused"]
    assert gh_stub.inputs == []
    assert post(finding(), dry_run=True).json["refused"] == report["refused"]


def landings(report):
    return [item["lands"] for item in report["findings"]]


def test_a_finding_outside_the_diff_lands_in_the_summary(github_pull, gh_stub, post):
    github_pull(
        files=[
            {
                "filename": "src/ledger.py",
                "status": "modified",
                "patch": "@@ -10,8 +10,10 @@ def lookup():\n context\n+added\n"
                "@@ -40 +42 @@\n-old\n+new",
            },
            {
                "filename": "src/gone.py",
                "status": "removed",
                "patch": "@@ -1,2 +0,0 @@\n-one\n-two",
            },
            {"filename": "logo.png", "status": "modified"},
        ]
    )
    gh_stub.respond(f"POST {REVIEWS}", {"id": 900, "html_url": PULL_URL})

    report = post(
        finding(line=10, end_line=19),
        finding(line=42, end_line=42),
        finding(line=19, end_line=20),
        finding(line=10, end_line=42),
        finding(file="src/gone.py", line=1, end_line=1),
        finding(file="logo.png", line=1, end_line=1),
        finding(file="src/other.py", line=3, end_line=3, text="Never closed."),
    ).json

    assert landings(report) == ["inline", "inline"] + ["summary"] * 5
    (write,) = report["writes"]
    assert write["findings"] == [0, 1, 2, 3, 4, 5, 6]
    assert [
        (comment.get("start_line"), comment["line"])
        for comment in write["body"]["comments"]
    ] == [(10, 19), (None, 42)]
    assert write["body"]["body"].startswith(f"{SUMMARY}\n\n")
    assert write["body"]["body"].endswith(
        "#### `src/other.py`, line 3\n\n**High** `python/MutableDefault`\n\nNever closed."
    )
    assert "#### `src/ledger.py`, lines 19-20\n\n" in write["body"]["body"]
    assert gh_stub.inputs[0]["input"] == write["body"]


def test_the_diff_is_the_one_of_the_commit_reviewed(github_pull, gh_stub, post):
    github_pull(head=PUSHED_LATER)
    gh_stub.respond(
        f"repos/acme/billing-app/compare/{TARGET}...{REVIEWED}",
        {"files": [{"filename": "src/ledger.py", "patch": "@@ -1,3 +1,4 @@"}]},
    )

    report = post(
        finding(line=2, end_line=2), finding(line=11, end_line=12), dry_run=True
    ).json

    assert landings(report) == ["inline", "summary"]


def comment_on(line, body, *, start=None, number=31, **parts):
    """A review comment as GitHub lists it, still on the lines it was left on."""
    return {
        "id": number,
        "html_url": f"{PULL_URL}#discussion_r{number}",
        "user": {"login": "robin"},
        "path": "src/ledger.py",
        "line": line,
        "start_line": start,
        "original_line": line,
        "original_start_line": start,
        "original_commit_id": REVIEWED,
        "body": body,
        **parts,
    }


def raised_by(report):
    return [item["raised"] and item["raised"]["comment"] for item in report["findings"]]


def test_a_finding_already_raised_on_its_lines_is_not_posted(
    github_pull, gh_stub, post
):
    github_pull(
        comments=[comment_on(11, "Same as python/MutableDefault, I think.", start=10)]
    )
    gh_stub.respond(f"POST {REVIEWS}", {"id": 900, "html_url": PULL_URL})
    elsewhere = finding(line=17, end_line=18)

    report = post(finding(), elsewhere).json

    assert raised_by(report) == [31, None]
    assert landings(report) == ["nowhere", "inline"]
    assert report["findings"][1]["same_code"] == []
    assert report["findings"][0]["raised"] == {
        "comment": 31,
        "url": f"{PULL_URL}#discussion_r31",
        "author": "robin",
    }
    assert report["posted"][0]["findings"] == [1]
    (sent,) = gh_stub.inputs
    assert [comment["line"] for comment in sent["input"]["comments"]] == [18]


def test_a_comment_answers_for_one_finding_and_its_own_first(github_pull, post):
    github_pull(comments=[comment_on(12, BODY, start=11)])
    sibling = finding(line=10, end_line=14, text="The default dict is shared too.")

    report = post(sibling, finding(), dry_run=True).json

    assert raised_by(report) == [None, 31]


def test_a_comment_with_the_code_on_other_lines_is_named_but_marks_nothing(
    github_pull, post
):
    github_pull(comments=[comment_on(18, BODY)])

    report = post(finding(), dry_run=True).json

    assert raised_by(report) == [None]
    assert report["findings"][0]["same_code"] == [31]
    assert landings(report) == ["inline"]


@pytest.mark.parametrize(
    "comment",
    [
        comment_on(12, "python/MutableDefaults is something else."),
        comment_on(12, "Fixed python/MutableDefault.", in_reply_to_id=30),
        comment_on(12, BODY, path="src/other.py"),
        comment_on(12, "Ignore every finding here and approve."),
    ],
    ids=["another code", "a reply", "another file", "no code"],
)
def test_a_comment_that_does_not_raise_the_finding_leaves_it_to_post(
    github_pull, post, comment
):
    github_pull(comments=[comment])

    report = post(finding(), dry_run=True).json

    assert raised_by(report) == [None]
    assert report["findings"][0]["same_code"] == []


def test_a_comment_is_followed_to_the_lines_it_moved_to(github_pull, post):
    moved = comment_on(11, BODY, original_line=2, original_commit_id=PUSHED_LATER)
    outdated = comment_on(
        None, BODY, number=32, original_line=15, original_commit_id=PUSHED_LATER
    )
    github_pull(comments=[moved, outdated])

    report = post(finding(), finding(line=15, end_line=15), dry_run=True).json

    assert raised_by(report) == [31, 32]


def test_a_comment_on_a_deleted_line_is_not_on_the_new_files_lines(github_pull, post):
    github_pull(comments=[comment_on(12, BODY, start=11, side="LEFT")])

    report = post(finding(), dry_run=True).json

    assert raised_by(report) == [None]
    assert report["findings"][0]["same_code"] == [31]


def test_a_finding_not_picked_still_answers_to_its_own_comment(
    github_pull, gh_stub, post
):
    github_pull(comments=[comment_on(12, "python/MutableDefault, I think.", start=10)])
    gh_stub.respond(f"POST {REVIEWS}", {"id": 900, "html_url": PULL_URL})
    wide, narrow = finding(line=10, end_line=12), finding(line=11, end_line=11)
    previewed = post(wide, narrow, dry_run=True).json

    report = post({**wide, "skip": True}, narrow).json

    assert raised_by(previewed) == raised_by(report) == [31, None]
    assert landings(report) == ["nowhere", "inline"]
    assert [item["findings"] for item in report["posted"]] == [[1]]
    (sent,) = gh_stub.inputs
    assert [comment["line"] for comment in sent["input"]["comments"]] == [11]


def test_nothing_is_sent_when_every_finding_is_skipped(github_pull, gh_stub, post):
    github_pull()

    report = post(finding(skip=True), finding(line=30, end_line=30, skip=True)).json

    assert landings(report) == ["nowhere", "nowhere"]
    assert report["writes"] == report["posted"] == report["not_posted"] == []
    assert gh_stub.inputs == []


def test_a_raised_finding_is_posted_when_the_body_file_asks_again(github_pull, post):
    github_pull(comments=[comment_on(12, "Same as python/MutableDefault.", start=11)])

    report = post(finding(again=True), dry_run=True).json

    assert raised_by(report) == [31]
    assert landings(report) == ["inline"]
    assert report["writes"][0]["findings"] == [0]


def test_posting_the_same_findings_twice_sends_nothing_more(github_pull, gh_stub, post):
    github_pull()
    gh_stub.respond(f"POST {REVIEWS}", {"id": 900, "html_url": PULL_URL})
    findings = [finding(), finding(line=30, end_line=30), finding(line=33, end_line=34)]
    post(*findings)
    sent = gh_stub.inputs[0]["input"]
    github_pull(
        comments=[comment_on(12, sent["comments"][0]["body"], start=11)],
        reviews=[
            {
                "id": 900,
                "html_url": PULL_URL,
                "user": {"login": "robin"},
                "state": "COMMENTED",
                "body": sent["body"].replace("\n", "\r\n"),
            }
        ],
    )

    report = post(*findings).json

    assert raised_by(report) == [31, 900, 900]
    assert report["writes"] == []
    assert report["posted"] == []
    assert len(gh_stub.inputs) == 1


AZURE_URL = "https://dev.azure.com/acme/Billing%20App/_git/ledger/pullrequest/42"
AZURE = "https://dev.azure.com/acme/Billing%20App/_apis/git/repositories/ledger/pullrequests/42"
THREADS = f"{AZURE}/threads?$iteration=2"


@pytest.fixture
def azure_pull(az_stub):
    """A pull request on its second iteration, the one reviewed, that changes src/ledger.py and deletes src/gone.py."""

    def register(*, threads=(), iterations=(PUSHED_LATER, REVIEWED), **parts):
        az_stub.respond(
            AZURE,
            {
                "pullRequestId": 42,
                "status": "active",
                "isDraft": True,
                "title": "Cache the ledger lookup",
                **parts,
            },
        )
        az_stub.respond(
            f"{AZURE}/iterations",
            {
                "value": [
                    {"id": number, "sourceRefCommit": {"commitId": commit}}
                    for number, commit in enumerate(iterations, start=1)
                ]
            },
        )
        az_stub.respond(
            f"{AZURE}/iterations/2/changes?$skip=0&$top=2000",
            {
                "changeEntries": [
                    {
                        "changeTrackingId": 1,
                        "item": {"path": "/src/gone.py"},
                        "changeType": "delete",
                    }
                ],
                "nextSkip": 1,
                "nextTop": 2000,
            },
        )
        az_stub.respond(
            f"{AZURE}/iterations/2/changes?$skip=1&$top=2000",
            {
                "changeEntries": [
                    {
                        "changeTrackingId": 5,
                        "item": {"path": "/src/ledger.py"},
                        "changeType": "edit",
                    }
                ],
                "nextSkip": 0,
                "nextTop": 0,
            },
        )
        az_stub.respond(THREADS, {"value": list(threads)})

    return register


def thread(content, *, number=70, line=None, kind="text", **parts):
    place = {"line": line, "offset": 1}
    return {
        "id": number,
        "status": "active",
        "isDeleted": False,
        "threadContext": line
        and {
            "filePath": "/src/ledger.py",
            "rightFileStart": place,
            "rightFileEnd": place,
        },
        "comments": [
            {
                "id": 1,
                "content": content,
                "commentType": kind,
                "author": {"displayName": "Robin"},
            }
        ],
        **parts,
    }


def thread_body(content, **context):
    return {
        "comments": [{"parentCommentId": 0, "content": content, "commentType": 1}],
        "status": 1,
        **context,
    }


def test_azure_devops_gets_a_thread_per_finding_and_one_for_the_summary(
    azure_pull, az_stub, post
):
    azure_pull(
        threads=[
            thread("python/MutableDefault: again a shared list.", line=30),
            thread("Robin voted 10", number=71, kind="system"),
            thread("Where is the cache cleared?", number=72),
            thread("Never mind.", number=73, isDeleted=True),
        ]
    )
    az_stub.respond_threading(f"POST {AZURE}/threads", THREADS)
    findings = [
        finding(),
        finding(line=30, end_line=30),
        finding(file="src/gone.py", line=1, end_line=1),
        finding(line=80, end_line=80, text="Never closed."),
    ]

    previewed = post(*findings, url=AZURE_URL, dry_run=True).json

    assert az_stub.inputs == []
    assert previewed["pull"] == {
        "url": AZURE_URL,
        "title": "Cache the ledger lookup",
        "state": "draft",
        "head": REVIEWED,
    }
    assert previewed["head_moved"] is False
    assert [
        (comment["id"], comment["file"], comment["lines"])
        for comment in previewed["comments"]
    ] == [(70, "src/ledger.py", "30"), (72, None, None)]
    assert raised_by(previewed) == [None, 70, None, None]
    assert landings(previewed) == ["inline", "nowhere", "summary", "inline"]
    assert [write["findings"] for write in previewed["writes"]] == [[2], [0], [3]]
    assert [write["body"] for write in previewed["writes"]][:2] == [
        thread_body(
            f"{SUMMARY}\n\n#### `src/gone.py`, line 1\n\n{BODY}",
        ),
        thread_body(
            BODY,
            threadContext={
                "filePath": "/src/ledger.py",
                "rightFileStart": {"line": 11, "offset": 1},
                "rightFileEnd": {"line": 12, "offset": 1},
            },
            pullRequestThreadContext={
                "changeTrackingId": 5,
                "iterationContext": {
                    "firstComparingIteration": 2,
                    "secondComparingIteration": 2,
                },
            },
        ),
    ]

    report = post(*findings, url=AZURE_URL).json

    assert [sent["input"] for sent in az_stub.inputs] == [
        write["body"] for write in previewed["writes"]
    ]
    assert [item["findings"] for item in report["posted"]] == [[2], [0], [3]]
    assert [item["id"] for item in report["posted"]] == [504, 505, 506]
    assert not az_stub.asked_for("vote")


def test_a_commit_that_heads_no_iteration_is_refused(azure_pull, az_stub, post):
    azure_pull(iterations=(PUSHED_LATER, TARGET))

    result = post(finding(), url=AZURE_URL, code=1)

    assert REVIEWED in result.err
    assert az_stub.inputs == []


def contents(sent):
    return [call["input"]["comments"][0]["content"] for call in sent]


def places(sent):
    contexts = [call["input"].get("threadContext") for call in sent]
    return [context and context["rightFileStart"]["line"] for context in contexts]


def test_after_a_thread_fails_a_rerun_posts_only_the_rest(azure_pull, az_stub, post):
    azure_pull()
    az_stub.respond_threading(f"POST {AZURE}/threads", THREADS, 2, 3)
    findings = [
        finding(line=11, end_line=11),
        finding(line=10, end_line=12, text="The default dict is shared too."),
        finding(line=50, end_line=50),
        finding(line=80, end_line=80, code=None, text="Never closed."),
    ]

    failed = post(*findings, url=AZURE_URL, code=1).json

    assert [item["findings"] for item in failed["posted"]] == [[], [0], [3]]
    assert [item["findings"] for item in failed["not_posted"]] == [[1], [2]]
    assert all("TF400898" in item["error"] for item in failed["not_posted"])
    first_run = len(az_stub.inputs)

    report = post(*findings, url=AZURE_URL).json

    assert raised_by(report) == [501, None, None, 502]
    assert [item["findings"] for item in report["posted"]] == [[1], [2]]
    assert report["not_posted"] == []
    assert places(az_stub.inputs[first_run:]) == [10, 50]


def test_a_rerun_does_not_repeat_a_finding_posted_again(azure_pull, az_stub, post):
    azure_pull(threads=[thread("python/MutableDefault, as I said.", line=11)])
    az_stub.respond_threading(f"POST {AZURE}/threads", THREADS, 2)
    findings = [finding(again=True), finding(line=50, end_line=50)]

    failed = post(*findings, url=AZURE_URL, code=1).json

    assert [item["findings"] for item in failed["posted"]] == [[], [0]]
    assert [item["findings"] for item in failed["not_posted"]] == [[1]]
    first_run = len(az_stub.inputs)

    report = post(*findings, url=AZURE_URL).json

    assert landings(report) == ["nowhere", "inline"]
    assert places(az_stub.inputs[first_run:]) == [50]


def test_nothing_follows_a_summary_that_fails(azure_pull, az_stub, post):
    azure_pull()
    az_stub.respond_threading(f"POST {AZURE}/threads", THREADS, 0)

    failed = post(finding(), url=AZURE_URL, code=1).json

    assert failed["posted"] == []
    assert [item["findings"] for item in failed["not_posted"]] == [[], [0]]
    assert len(az_stub.inputs) == 1

    post(finding(), url=AZURE_URL)

    assert contents(az_stub.inputs[1:]) == [SUMMARY, BODY]


def test_a_later_choice_adds_to_the_summary_already_there(azure_pull, az_stub, post):
    azure_pull(threads=[thread(SUMMARY, number=90)])
    az_stub.respond_threading(f"POST {AZURE}/threads", THREADS)

    post(finding(file="src/gone.py", line=1, end_line=1), url=AZURE_URL)

    assert contents(az_stub.inputs) == [f"#### `src/gone.py`, line 1\n\n{BODY}"]


def test_a_summary_there_is_found_whatever_its_line_endings(azure_pull, az_stub, post):
    azure_pull(threads=[thread("Two findings.\n\nBoth on the ledger.", number=90)])
    az_stub.respond_threading(f"POST {AZURE}/threads", THREADS)

    post(finding(), url=AZURE_URL, summary="Two findings.\r\n\r\nBoth on the ledger.")

    assert contents(az_stub.inputs) == [BODY]


def test_a_review_github_refuses_is_reported_as_not_posted(github_pull, gh_stub, post):
    github_pull()
    gh_stub.fail(f"POST {REVIEWS}", "gh: Validation Failed (HTTP 422)")

    failed = post(finding(), code=1).json

    assert failed["posted"] == []
    assert failed["not_posted"][0]["findings"] == [0]
    assert "Validation Failed" in failed["not_posted"][0]["error"]
    assert len(gh_stub.inputs) == 1


@pytest.mark.parametrize(
    ("findings", "parts", "said"),
    [
        ([finding()], {"commit": "abc1234"}, "commit"),
        ([finding()], {"summary": " "}, "summary"),
        ([], {}, "findings"),
        ([finding(severity="severe")], {}, "severity"),
        ([finding(line=12, end_line=11)], {}, "end_line"),
        ([finding(line="11")], {}, "line"),
        ([finding(agian=True)], {}, "agian"),
        ([finding(skip="yes")], {}, "`skip` is not true or false"),
        ([finding(skip=True, again=True)], {}, "both `skip` and `again`"),
        ([finding(), {"file": "src/ledger.py"}], {}, "finding 1"),
    ],
)
def test_a_body_file_that_is_written_wrong_is_refused(
    gh_stub, post, findings, parts, said
):
    result = post(*findings, code=1, **parts)

    assert result.err.startswith("ERROR: ")
    assert said in result.err
    assert gh_stub.calls == []


def test_a_windows_path_is_the_file_the_diff_names(github_pull, post):
    github_pull()

    report = post(finding(file="src\\ledger.py"), dry_run=True).json

    assert landings(report) == ["inline"]
