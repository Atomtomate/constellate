# `scripts/`

Small checks on a bare Python, nothing to install. They report and change nothing, except
`remove_worktree.py`. All of them start git through `git_cmd.py`.

| Script | What it does | Who runs it |
|--------|--------------|-------------|
| `gates.py` | Runs the checks a change calls for: `--staged` the fast ones, `--branch` all. | The git hooks |
| `check_docs.py` | Does every relative link and heading exist, every ADR a document names, and does the ADR index give each its status, and is no letter of an open question used twice? | Hooks and build |
| `check_layering.py` | Do the API's imports follow [`docs/03`](../docs/03-architecture.md), does SQL stay in `repos/`? | Hooks and build |
| `check_pr.py` | Does a pull request that is marked ready go into `main`, wait on nothing, and say which commit was reviewed, with no code changed after it? | The build |
| `review_briefs.py` | Prints the brief for the `pr-review` agent, and says when the agents are out of date. | The session, once per pull request |
| `remove_worktree.py` | Removes a finished worktree, unless something in it would be lost. `git worktree list` names them. | A session, by hand |

The build is `.github/workflows/`; `tests/test_checks.py` fails when the hooks and the build differ.

## The boards

Two projects on GitHub, each with a `Status` of `Todo`, `In Progress` and `Done`: **7** for product
work, with a roadmap milestone, and **8** for the agent setup, with the label `agents` and none.
Closing an issue moves it to Done, and nothing checks the boards any more. The rest is done on the
PC, since a cloud session is refused `gh project`:

```
gh project item-add <7|8> --owner Atomtomate --url <issue url>
gh project item-list <7|8> --owner Atomtomate --format json --limit 200
gh project field-list <7|8> --owner Atomtomate --format json
gh project item-edit --project-id <node id> --id <item id> --field-id <Status id> --single-select-option-id <option id>
```
