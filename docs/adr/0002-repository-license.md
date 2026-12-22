# 0002. License the repository under MIT

- Status: Accepted
- Date: 2026-12-22

## Context

The repository is public from the first day. Without a license, default copyright applies and nobody else may legally reuse the code.

The planned sensor helper will talk to PawnIO, whose driver is licensed under GPL-2.0-or-later with a special exception. The exact obligations for the helper are not known yet, so the repository license should not limit the options there.

## Decision

The repository is licensed under the MIT License.

`sensor-helper/` may later receive its own license. That decision belongs to the helper stage and will get a separate record.

## Alternatives

- **Apache-2.0.** Also permissive, with an explicit patent grant. It is longer, and it is incompatible with GPL-2.0-only code according to the FSF.
- **GPL-3.0.** Keeps derivative works open, but discourages reuse in proprietary projects, which is not a goal here.
- **No license.** Leaves the code visible but not legally reusable.

## Consequences

- Anyone may use, modify and redistribute the code, including commercially, if they keep the copyright notice.
- MIT is compatible with the GPL, so the code can be combined with GPL components.
- There is no explicit patent grant.
- If `sensor-helper/` gets a different license, the README must state which license covers which directory.
