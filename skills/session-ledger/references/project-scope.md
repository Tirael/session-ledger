# Project-scoped ledger paths

Parallel agent sessions in **different projects must not share one day file**.
`session_id` only separates conversations inside one project’s ledger — it does
not isolate repositories.

## Resolve the project root every turn

Before appending, determine **this turn’s project root**:

1. Prefer the workspace / folder the host associates with the chat (hook `cwd`,
   active workspace folder, or the git repo that contains the files you edited).
2. From that directory run:

   ```bash
   git rev-parse --show-toplevel
   ```

3. If there is no git root, use the host workspace folder root for this chat —
   never `$HOME`, never a sibling repo, never “the first folder in a multi-root
   workspace” unless that folder is actually the one for this session.
4. In a multi-root workspace, pick the root that owns the files touched this
   turn (or the folder the user opened for this chat). Do **not** default to
   workspace[0] when the session belongs to another root.

Ledger path:

```text
<project_root>/session-ledger/YYYY-MM-DD.yaml
```

## Required `project` on every entry

```yaml
project:
  name: session-ledger                    # basename of project_root
  root: /absolute/path/to/session-ledger  # the project_root used for this write
  remote: https://github.com/org/repo     # optional; git remote get-url origin
```

Rules:

- `project.root` **must** be the directory that contains the `session-ledger/`
  folder you are appending to.
- `project.name` **must** equal the basename of `project.root`.
- If either check fails, fix the path — do not append to the wrong repo.
- Do not copy an entry into another project’s day file to “keep one log”.

## User-level vs project-level skills

A skill installed under `~/.cursor/skills/` or `~/.agents/skills/` still must
resolve **per-session project root** as above. Global install is not a shared
ledger. Prefer project-level install (`.cursor/skills/` inside each repo) when
possible so the default cwd is already correct.

## Hooks

Hooks must:

1. Read the session `cwd` (or equivalent) from the host payload.
2. Resolve `git rev-parse --show-toplevel` from that cwd.
3. Append only under that toplevel’s `session-ledger/`.
4. Set `project.name` / `project.root` (and `remote` when known) on the entry.

Never hard-code a single ledger path for all repos.
