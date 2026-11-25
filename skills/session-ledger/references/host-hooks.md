# Automatic logging with host hooks

Agent Skills are loaded on demand: the host decides when to activate a skill.
A skill alone cannot guarantee an end-of-turn callback. If the team needs a
ledger entry after **every** turn, add a host-level rule or hook that either
reminds the agent to use this skill or appends the entry itself.

## What the hook needs

To fill an entry without guessing, the hook should provide:

- **Project root** for this session (see below) → `project.name` / `project.root`
- `session_id` and `session_started_at`
- turn start/finish timestamps (for `since_t0` and `duration_sec`)
- requested/used model and `model_variant`
- input/output token counts and billed cost, when available
- the user request and a short outcome

If a field is unavailable, write `null` / `unknown` — never invent it.

## Project scope (required)

Hooks must isolate projects. Never append every chat into one shared file.

1. Read the session `cwd` (or equivalent) from the host payload.
2. Resolve the git toplevel:

   ```bash
   git -C "$cwd" rev-parse --show-toplevel
   ```

3. Append only to:

   ```text
   <toplevel>/session-ledger/YYYY-MM-DD.yaml
   ```

4. Set on the entry:

   ```yaml
   project:
     name: <basename of toplevel>
     root: <absolute toplevel>
     remote: <git -C toplevel remote get-url origin>  # optional
   ```

5. Refuse to write if `cwd` resolves to `$HOME`, a different repo than the chat
   belongs to, or if `project.root` would not contain the day file path.

Details: `project-scope.md`.

## Host examples

Check your host's current documentation; hook names and payloads change.

### Claude Code

Use a `Stop` hook in `.claude/settings.json` to run a script after the agent
finishes a turn. The hook receives JSON on stdin (session id, transcript path,
cwd). Resolve git toplevel from that `cwd`, then append under
`<toplevel>/session-ledger/YYYY-MM-DD.yaml`.

### Cursor

Use an end-of-turn / stop hook from Cursor’s current hooks reference to run the
same script. Prefer the workspace folder bound to the chat (not an arbitrary
multi-root `[0]`). Map only the fields the hook actually exposes.

### Codex

Use the `notify` command or a wrapper script around the CLI. Resolve project
root from the working directory of that run. If the host does not expose
usage/cost, leave those fields null.

### Gemini CLI

Use an extension/hook if available, or invoke the skill manually with
`/skills`. Do not assume a hook exists; when it does, still scope by git root.

## Safer default

If you cannot add a hook, keep the skill manual: invoke it at the end of a
turn or ask the agent to log the turn. The ledger stays accurate because every
entry is explicit — and still must use the correct project root.
