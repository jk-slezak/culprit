# 0001. Record architecture decisions

- Status: Accepted
- Date: 2026-12-22

## Context

The project spans an agent, a backend, a database, a native helper and a dashboard, and it is built in stages over several weeks. The code shows what was built, but not why, or which options were rejected.

## Decision

I record each architecturally significant decision as a short Markdown file in `docs/adr/`, named `NNNN-title.md` with consecutive numbers.

Each record has four sections: Context, Decision, Alternatives and Consequences. It also has a status: Proposed, Accepted, or Superseded by a later record.

An accepted record is not rewritten when the decision changes. A new record supersedes it, and only the status of the old one is updated.

## Alternatives

- **Commit messages and pull request descriptions only.** No extra files, but the reasoning is scattered and hard to find later.
- **A wiki or an external document.** Easier to edit, but it is not versioned or reviewed together with the code.
- **One growing design document.** A single place to read, but edits overwrite the history of earlier decisions.

## Consequences

- The reasoning is versioned next to the code it explains.
- Every significant decision costs a few extra minutes of writing.
- Readers must check the status, because old records stay in the repository.
