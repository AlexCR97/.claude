# Pull request bodies carry no decisions

[ADR 0008](0008-a-ship-run-may-commit-push-and-open-pull-requests.md) had a ship run list its decisions about the code in the pull request body, where a reviewer judges them. In practice the section turned every reviewed pull request into a long read: each decision came with its why, what it was chosen over and its cost if wrong, and most of them were nothing a reviewer had to act on.

So the pull request body has no Decisions section. The journal is the one record of a run's decisions, as it already was for the process ones. A decision about the code that a reviewer must act on or weigh, such as a one-way door, a case left out or an assumption about the data, becomes one line under Pre-merge, which already holds what whoever reviews or merges must weigh. A repository's own template that asks for decisions gets those Pre-merge lines there, or `None.` The body has a budget of about 200 words outside the verdict table.

We rejected keeping a count or a link to the journal in the body: a line a reviewer cannot act on is a line they read for nothing. The cost is a decision a run judged not worth a reviewer's attention that was: it is found only in the journal, on the ticket upstream for a remote ticket.
