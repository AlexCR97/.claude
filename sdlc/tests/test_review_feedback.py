"""A pull request's feedback listed and answered, through `review feedback` and `review reply`."""

import json

import pytest

PULL_URL = "https://github.com/acme/billing-app/pull/7"
PULL = "repos/acme/billing-app/pulls/7"
ISSUE_COMMENTS = "repos/acme/billing-app/issues/7/comments"
THREADS = "graphql ReviewThreads"
HEAD = "a" * 40
ME = "pablo"


def comment(number, text="Is this ever empty?", author="robin", **parts):
    """A review comment as GraphQL lists it in a thread."""
    return {
        "fullDatabaseId": str(number),
        "url": f"{PULL_URL}#discussion_r{number}",
        "body": text,
        "state": "SUBMITTED",
        "author": {"login": author},
        **parts,
    }


def thread(*comments, more=False, **parts):
    return {
        "isResolved": False,
        "isOutdated": False,
        "path": "src/ledger.py",
        "line": 12,
        "startLine": 11,
        "originalLine": 12,
        "originalStartLine": 11,
        "diffSide": "RIGHT",
        "comments": {"pageInfo": {"hasNextPage": more}, "nodes": list(comments)},
        **parts,
    }


def threads_page(*threads, cursor=None):
    page = {"hasNextPage": cursor is not None, "endCursor": cursor}
    connection = {"pageInfo": page, "nodes": list(threads)}
    return {"data": {"repository": {"pullRequest": {"reviewThreads": connection}}}}


@pytest.fixture
def github_pull(gh_stub):
    """An open pull request by the signed-in user's colleague, with no feedback yet."""

    def register(*, threads=(), reviews=(), comments=(), **parts):
        gh_stub.respond("user", {"login": ME})
        gh_stub.respond(
            PULL,
            {
                "number": 7,
                "state": "open",
                "merged": False,
                "draft": False,
                "html_url": PULL_URL,
                "title": "Cache the ledger lookup",
                "user": {"login": "sam"},
                "head": {
                    "sha": HEAD,
                    "ref": "feat/cache",
                    "repo": {"clone_url": "https://github.com/sam/billing-app.git"},
                },
                "base": {"ref": "main"},
                **parts,
            },
        )
        gh_stub.respond(THREADS, threads_page(*threads))
        gh_stub.respond(f"{PULL}/reviews", list(reviews))
        gh_stub.respond(ISSUE_COMMENTS, list(comments))

    return register


@pytest.fixture
def feedback(run_cli):
    def run(url=PULL_URL, code=0):
        result = run_cli("review", "feedback", "--pr", url)
        assert result.code == code, result.err
        return result

    return run


def listed(report):
    return [item["id"] for item in report["items"]]


def test_an_unresolved_thread_is_listed_and_a_resolved_one_is_not(
    github_pull, feedback
):
    github_pull(
        threads=[
            thread(comment(31), comment(32, "Only on Mondays.", author="sam")),
            thread(comment(40), isResolved=True),
            thread(
                comment(50, "Still wrong."),
                isOutdated=True,
                line=None,
                startLine=None,
                originalLine=20,
                originalStartLine=None,
            ),
            thread(comment(60, "Why drop it?"), diffSide="LEFT"),
        ]
    )

    report = feedback().json

    assert listed(report) == ["thread:31", "thread:50", "thread:60"]
    assert report["items"][0] == {
        "id": "thread:31",
        "url": f"{PULL_URL}#discussion_r31",
        "author": "robin",
        "file": "src/ledger.py",
        "lines": "11-12",
        "outdated": False,
        "comments": [
            {
                "author": "robin",
                "url": f"{PULL_URL}#discussion_r31",
                "text": "Is this ever empty?",
            },
            {
                "author": "sam",
                "url": f"{PULL_URL}#discussion_r32",
                "text": "Only on Mondays.",
            },
        ],
    }
    assert (report["items"][1]["lines"], report["items"][1]["outdated"]) == ("20", True)
    assert report["items"][2]["lines"] is None


def test_every_page_of_threads_is_read(github_pull, gh_stub, feedback):
    github_pull()
    gh_stub.respond_in_turn(
        THREADS,
        threads_page(thread(comment(31)), cursor="page-2"),
        threads_page(thread(comment(50))),
    )

    report = feedback().json

    assert listed(report) == ["thread:31", "thread:50"]
    assert gh_stub.asked_for("after=page-2")


def test_a_thread_too_long_to_read_whole_fails(github_pull, feedback):
    github_pull(threads=[thread(comment(31), more=True)])

    result = feedback(code=1)

    assert "more than 100 comments" in result.err
    assert result.out == ""


def test_a_resolved_thread_too_long_to_read_whole_is_left_out(github_pull, feedback):
    github_pull(
        threads=[
            thread(comment(31), more=True, isResolved=True),
            thread(comment(40)),
        ]
    )

    assert listed(feedback().json) == ["thread:40"]


def review(number, text, state="COMMENTED", author="robin"):
    return {
        "id": number,
        "html_url": f"{PULL_URL}#pullrequestreview-{number}",
        "user": {"login": author},
        "state": state,
        "body": text,
    }


def said(number, text, author="robin"):
    """A comment in the conversation of the pull request."""
    return {
        "id": number,
        "html_url": f"{PULL_URL}#issuecomment-{number}",
        "user": {"login": author},
        "body": text,
    }


def test_review_bodies_and_conversation_comments_are_listed(github_pull, feedback):
    github_pull(
        reviews=[
            review(900, "Please add a test."),
            review(901, "  ", state="APPROVED"),
            review(902, "Still drafting.", state="PENDING"),
            review(903, "Looks good from me too.", author=ME),
        ],
        comments=[
            said(70, "Does this need a flag?", author="release-bot[bot]"),
            said(71, "sdlc-proof `2026-12-30T10-00-00Z`\n\n# Proof"),
            said(72, "\ufeffsdlc-plan\r\n\r\n# Plan"),
            said(73, "Why does sdlc-plan show up here?", author=ME),
        ],
    )

    report = feedback().json

    assert listed(report) == ["review:900", "review:903", "comment:70", "comment:73"]
    assert report["items"][0] == {
        "id": "review:900",
        "url": f"{PULL_URL}#pullrequestreview-900",
        "author": "robin",
        "file": None,
        "lines": None,
        "outdated": False,
        "comments": [
            {
                "author": "robin",
                "url": f"{PULL_URL}#pullrequestreview-900",
                "text": "Please add a test.",
            }
        ],
    }


def marked(item, text="Done in abc123."):
    return f"{text}\n\n<!-- sdlc-address-review item={item} -->"


def test_an_answered_item_is_skipped_and_a_thread_written_in_again_is_not(
    github_pull, feedback
):
    github_pull(
        threads=[
            # Answered: the last comment carries the marker, whoever posted it.
            thread(comment(1), comment(2, marked("thread:1"), author="sam")),
            # Answered: the signed-in user replied by hand.
            thread(comment(3), comment(4, "Fixed.", author=ME)),
            # Listed: the signed-in user's own finding, with no reply.
            thread(comment(5, "**High** shared list.", author=ME)),
            # Listed: the reviewer wrote again after the reply.
            thread(
                comment(6),
                comment(7, marked("thread:6"), author=ME),
                comment(8, "Still broken."),
            ),
            # Listed: quoting a marker mid-text answers nothing.
            thread(comment(9), comment(10, f"> {marked('thread:9')}\n\nNo.")),
        ],
        reviews=[review(900, "Please add a test."), review(901, "Rename this.")],
        comments=[
            said(70, "Does this need a flag?"),
            said(71, "And a changelog?"),
            said(72, marked("review:900"), author=ME),
            said(73, marked("comment:70", "No flag needed."), author=ME),
            # Another account's marker answers no review body or comment,
            # though the comment carrying it is a reply and not feedback.
            said(74, marked("comment:71", "Me too."), author="robin"),
            said(75, "I will look tomorrow.", author=ME),
        ],
    )

    report = feedback().json

    assert listed(report) == [
        "thread:5",
        "thread:6",
        "thread:9",
        "review:901",
        "comment:71",
        "comment:75",
    ]


def test_the_report_says_where_the_pull_request_stands(github_pull, feedback):
    github_pull()

    report = feedback().json

    assert report["pull"] == {
        "url": PULL_URL,
        "title": "Cache the ledger lookup",
        "state": "open",
        "author": "sam",
        "mine": False,
        "head": HEAD,
        "head_branch": "feat/cache",
        "head_repository": "https://github.com/sam/billing-app.git",
        "base_branch": "main",
    }


def test_the_signed_in_users_own_draft_is_theirs_and_open(github_pull, feedback):
    # A fork that was deleted has no repository to push to.
    github_pull(
        draft=True,
        user={"login": ME},
        head={"sha": HEAD, "ref": "feat/cache", "repo": None},
    )

    pull = feedback().json["pull"]

    assert (pull["state"], pull["mine"], pull["head_repository"]) == (
        "draft",
        True,
        None,
    )


@pytest.mark.parametrize(("merged", "state"), [(False, "closed"), (True, "merged")])
def test_a_pull_request_that_is_over_is_refused(github_pull, feedback, merged, state):
    github_pull(state="closed", merged=merged, threads=[thread(comment(31))])

    report = feedback(code=4).json

    assert report["pull"]["state"] == state
    assert state in report["refused"]
    assert report["items"] == []


AZURE_URL = "https://dev.azure.com/acme/Billing%20App/_git/ledger/pullrequest/42"
ORGANIZATION = "https://dev.azure.com/acme"
AZURE = f"{ORGANIZATION}/Billing%20App/_apis/git/repositories/ledger/pullrequests/42"
THREAD_LIST = f"{AZURE}/threads?$iteration=2"
MY_ID = "1111-mine"


def wrote(text="Is this ever empty?", who="Robin", number=1, **parts):
    """A comment of an Azure DevOps thread."""
    return {
        "id": number,
        "content": text,
        "commentType": "text",
        "author": {"id": MY_ID if who == "Pablo" else f"{who}-id", "displayName": who},
        **parts,
    }


def azure_thread(number, *comments, line=None, status="active", **parts):
    place = {"line": line, "offset": 1}
    return {
        "id": number,
        "status": status,
        "isDeleted": False,
        "threadContext": line
        and {
            "filePath": "/src/ledger.py",
            "rightFileStart": place,
            "rightFileEnd": place,
        },
        "comments": list(comments),
        **parts,
    }


@pytest.fixture
def azure_pull(az_stub):
    """A pull request on its second iteration, opened by someone else."""

    def register(*, threads=(), **parts):
        az_stub.respond(
            f"{ORGANIZATION}/_apis/connectionData",
            {"authenticatedUser": {"id": MY_ID}},
        )
        az_stub.respond(
            AZURE,
            {
                "pullRequestId": 42,
                "status": "active",
                "isDraft": False,
                "title": "Cache the ledger lookup",
                "createdBy": {"id": "sam-id", "displayName": "Sam"},
                "sourceRefName": "refs/heads/feat/cache",
                "targetRefName": "refs/heads/main",
                **parts,
            },
        )
        az_stub.respond(
            f"{AZURE}/iterations",
            {
                "value": [
                    {"id": 1, "sourceRefCommit": {"commitId": "b" * 40}},
                    {"id": 2, "sourceRefCommit": {"commitId": HEAD}},
                ]
            },
        )
        az_stub.respond(THREAD_LIST, {"value": list(threads)})

    return register


def test_azure_devops_lists_its_open_threads(azure_pull, feedback):
    azure_pull(
        threads=[
            azure_thread(70, wrote(), line=30),
            azure_thread(
                71, wrote("Robin voted 10", commentType="system"), status=None
            ),
            azure_thread(72, wrote("Where is the cache cleared?"), status="pending"),
            azure_thread(73, wrote("Never mind."), isDeleted=True),
            azure_thread(74, wrote("Gone.", isDeleted=True)),
            azure_thread(75, wrote(), status="fixed"),
            azure_thread(76, wrote(), status="wontFix"),
            azure_thread(77, wrote(), status="closed"),
            azure_thread(78, wrote(), status="byDesign"),
            azure_thread(79, wrote(), wrote("Fixed.", "Pablo", 2)),
            azure_thread(80, wrote("**High** shared list.", "Pablo")),
            azure_thread(81, wrote(), wrote(marked("thread:81"), "Sam", 2)),
            azure_thread(
                82,
                wrote(),
                wrote(marked("thread:82"), "Pablo", 2),
                wrote("Still broken.", number=3),
                wrote("Oops.", number=4, isDeleted=True),
            ),
            azure_thread(83, wrote("Posted by a bot."), status=None),
        ]
    )

    report = feedback(AZURE_URL).json

    assert report["pull"] == {
        "url": AZURE_URL,
        "title": "Cache the ledger lookup",
        "state": "open",
        "author": "Sam",
        "mine": False,
        "head": HEAD,
        "head_branch": "feat/cache",
        "head_repository": "https://dev.azure.com/acme/Billing%20App/_git/ledger",
        "base_branch": "main",
    }
    assert listed(report) == [
        "thread:70",
        "thread:72",
        "thread:80",
        "thread:82",
        "thread:83",
    ]
    assert report["items"][0] == {
        "id": "thread:70",
        "url": f"{AZURE_URL}?discussionId=70",
        "author": "Robin",
        "file": "src/ledger.py",
        "lines": "30",
        "outdated": False,
        "comments": [{"author": "Robin", "url": None, "text": "Is this ever empty?"}],
    }
    assert (report["items"][1]["file"], report["items"][1]["lines"]) == (None, None)


def test_a_fork_on_azure_devops_is_where_the_branch_is_pushed(azure_pull, feedback):
    fork = "https://dev.azure.com/acme/Billing%20App/_git/ledger-sam"
    azure_pull(
        createdBy={"id": MY_ID, "displayName": "Pablo"},
        forkSource={"repository": {"remoteUrl": fork}},
    )

    pull = feedback(AZURE_URL).json["pull"]

    assert (pull["mine"], pull["head_repository"]) == (True, fork)


def test_an_azure_devops_pull_request_that_is_over_is_refused(azure_pull, feedback):
    azure_pull(status="completed")

    assert feedback(AZURE_URL, code=4).json["pull"]["state"] == "merged"


@pytest.fixture
def reply(run_cli, tmp_path):
    def run(*replies, url=PULL_URL, code=0, body=None):
        path = tmp_path / "replies.json"
        content = {
            "replies": [{"item": i, "text": t, "comments": c} for i, t, c in replies]
        }
        path.write_text(json.dumps(body or content), encoding="utf-8")
        result = run_cli("review", "reply", "--pr", url, "--body-file", str(path))
        assert result.code == code, result.err
        return result

    return run


REPLIES_31 = f"{PULL}/comments/31/replies"
ANSWERABLE = {
    "threads": [thread(comment(31), comment(32, "Only on Mondays."))],
    "reviews": [review(900, "Please add a test.")],
    "comments": [said(70, "Does this need a flag?")],
}


def test_each_reply_goes_where_its_item_is_and_nothing_is_resolved(
    github_pull, gh_stub, reply
):
    github_pull(**ANSWERABLE)
    gh_stub.respond(f"POST {REPLIES_31}", {"html_url": f"{PULL_URL}#discussion_r99"})
    gh_stub.respond(
        f"POST {ISSUE_COMMENTS}", {"html_url": f"{PULL_URL}#issuecomment-99"}
    )

    report = reply(
        ("thread:31", "Guarded in abc123.\r\n", 2),
        ("review:900", "Added in abc123.", 1),
        ("comment:70", "No, it is always on: naïve callers included.", 1),
    ).json

    assert [(sent["args"][1], sent["input"]) for sent in gh_stub.inputs] == [
        (
            REPLIES_31,
            {"body": marked("thread:31", "Guarded in abc123.")},
        ),
        (
            ISSUE_COMMENTS,
            {
                "body": marked(
                    "review:900",
                    f"In reply to {PULL_URL}#pullrequestreview-900\n\nAdded in abc123.",
                )
            },
        ),
        (
            ISSUE_COMMENTS,
            {
                "body": marked(
                    "comment:70",
                    f"In reply to {PULL_URL}#issuecomment-70\n\n"
                    "No, it is always on: naïve callers included.",
                )
            },
        ),
    ]
    assert report["posted"] == [
        {"item": "thread:31", "url": f"{PULL_URL}#discussion_r99"},
        {"item": "review:900", "url": f"{PULL_URL}#issuecomment-99"},
        {"item": "comment:70", "url": f"{PULL_URL}#issuecomment-99"},
    ]
    assert not gh_stub.asked_for("resolveReviewThread")


GOOD = {"item": "thread:31", "text": "Guarded.", "comments": 2}


@pytest.mark.parametrize(
    ("body", "complaint"),
    [
        ({"replies": [GOOD, {**GOOD, "item": "thread:32"}]}, "thread:32"),
        ({"replies": [GOOD, {**GOOD, "resolve": True}]}, "resolve"),
        ({"replies": [GOOD, GOOD]}, "twice"),
        ({"replies": [GOOD, {**GOOD, "item": "review:900", "text": " "}]}, "text"),
        ({"replies": [GOOD, {"text": "A.", "comments": 1}]}, "item"),
        ({"replies": [{"item": "thread:31", "text": "A."}]}, "comments"),
        ({"replies": [{**GOOD, "comments": 0}]}, "comments"),
        ({"replies": [{**GOOD, "comments": "2"}]}, "comments"),
        ({"replies": [{**GOOD, "comments": True}]}, "comments"),
        ({"replies": [GOOD], "resolve": True}, "replies"),
        ({"replies": []}, "replies"),
    ],
)
def test_a_wrong_reply_file_sends_nothing(github_pull, gh_stub, reply, body, complaint):
    github_pull(**ANSWERABLE)

    result = reply(body=body, code=1)

    assert complaint in result.err
    assert gh_stub.inputs == []


def test_no_reply_goes_on_a_pull_request_that_is_over(github_pull, gh_stub, reply):
    github_pull(state="closed", merged=True, **ANSWERABLE)

    report = reply(("thread:31", "Guarded.", 2), code=4).json

    assert "merged" in report["refused"]
    assert gh_stub.inputs == []


def test_a_thread_written_in_since_it_was_listed_gets_no_reply(
    github_pull, gh_stub, reply
):
    github_pull(**ANSWERABLE)
    gh_stub.respond(
        f"POST {ISSUE_COMMENTS}", {"html_url": f"{PULL_URL}#issuecomment-99"}
    )

    report = reply(("thread:31", "Guarded.", 1), ("review:900", "Added.", 1)).json

    assert report["changed"] == ["thread:31"]
    assert [item["item"] for item in report["posted"]] == ["review:900"]
    assert report["not_posted"] == []
    assert len(gh_stub.inputs) == 1


def test_one_failed_reply_stops_no_other_and_a_rerun_posts_only_it(
    github_pull, gh_stub, reply
):
    github_pull(**ANSWERABLE)
    gh_stub.fail(f"POST {REPLIES_31}", "gh: Validation Failed (HTTP 422)")
    gh_stub.respond(
        f"POST {ISSUE_COMMENTS}", {"html_url": f"{PULL_URL}#issuecomment-99"}
    )
    replies = [
        ("thread:31", "Guarded.", 2),
        ("review:900", "Added.", 1),
        ("comment:70", "No.", 1),
    ]

    failed = reply(*replies, code=1).json

    assert [item["item"] for item in failed["posted"]] == ["review:900", "comment:70"]
    ((missed),) = failed["not_posted"]
    assert missed["item"] == "thread:31"
    assert "Validation Failed" in missed["error"]
    assert len(gh_stub.inputs) == 3

    github_pull(
        threads=ANSWERABLE["threads"],
        reviews=ANSWERABLE["reviews"],
        comments=[
            *ANSWERABLE["comments"],
            said(98, gh_stub.inputs[1]["input"]["body"], author=ME),
            said(99, gh_stub.inputs[2]["input"]["body"], author=ME),
        ],
    )
    gh_stub.respond(f"POST {REPLIES_31}", {"html_url": f"{PULL_URL}#discussion_r99"})

    report = reply(*replies).json

    assert [item["item"] for item in report["posted"]] == ["thread:31"]
    assert report["answered"] == ["review:900", "comment:70"]
    assert report["not_posted"] == []
    assert len(gh_stub.inputs) == 4


def test_azure_devops_replies_in_the_thread_and_leaves_its_status(
    azure_pull, az_stub, reply
):
    azure_pull(
        threads=[
            azure_thread(70, wrote(), line=30),
            azure_thread(72, wrote("Where is the cache cleared?"), status="pending"),
            azure_thread(79, wrote(), wrote("Fixed.", "Pablo", 2)),
        ]
    )
    az_stub.respond(f"POST {AZURE}/threads/70/comments", {"id": 2})
    az_stub.respond(f"POST {AZURE}/threads/72/comments", {"id": 2})

    report = reply(
        ("thread:70", "Guarded in abc123.", 1),
        ("thread:72", "On every write.", 1),
        ("thread:79", "Fixed.", 2),
        url=AZURE_URL,
    ).json

    assert [sent["input"] for sent in az_stub.inputs] == [
        {
            "parentCommentId": 1,
            "content": marked("thread:70", "Guarded in abc123."),
            "commentType": 1,
        },
        {
            "parentCommentId": 1,
            "content": marked("thread:72", "On every write."),
            "commentType": 1,
        },
    ]
    assert report["posted"] == [
        {"item": "thread:70", "url": f"{AZURE_URL}?discussionId=70"},
        {"item": "thread:72", "url": f"{AZURE_URL}?discussionId=72"},
    ]
    assert report["answered"] == ["thread:79"]
    assert not az_stub.asked_for("patch")
