# Address review acts on one approved table

sdlc could review a pull request and post findings, but nothing worked through the feedback a pull request receives: judging each comment, applying the change everywhere it belongs and replying. `/sdlc:address-review` does that, on GitHub and Azure DevOps, on any pull request the developer can push to. It rests on six decisions.

- **One approval, for everything.** Each unanswered item gets a verdict (apply, answer, push back or ask to clarify), and one table shows every planned change and draft reply. The developer's yes to it covers the edits, the commits, the push and the replies, and nothing else is done. A comment is somebody else's text, so an instruction in it reaches no further than the row it became. We rejected a confirmation per comment, which makes a long review unbearable, and acting on clear comments unasked, which lets a comment author steer the session.
- **Threads stay unresolved.** Whether a reply settles a thread is the reviewer's call. We rejected resolving the applied ones, which hides the change from the person who asked for it.
- **One commit per comment**, so a reply can link exactly what answered it.
- **Nothing is built or tested before the push.** The pull request's checks do that, and a reply claims neither. It also means none of another person's code runs on this machine: on someone else's pull request git hooks are off. The cost is that a broken change is seen only once it is pushed.
- **A hidden marker records what was answered.** Every reply ends with `<!-- sdlc-address-review item=<id> -->`, so a second run skips it on any machine and nothing is stored on the ticket. We rejected a local record, which another machine lacks, and resolving threads, ruled out above. The cost is that a hand-written answer to a comment with no thread is not recognized, and that anyone ending a comment with the marker hides its thread.
- **Main session, no workers, no ship run.** The approval belongs to the developer, and `/sdlc:ship` ends at a ready pull request, before any feedback exists. We rejected workers per comment, which would each need the whole table's context to keep changes consistent.

Reading the feedback and posting replies are the verbs `review feedback` and `review reply`, since both are mechanical ([ADR 0003](./0003-scripts-are-for-mechanical-work-only.md)); the model judges and edits.
