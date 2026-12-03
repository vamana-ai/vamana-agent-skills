---
name: vamana
description: Use this skill for anything on the Vamana video platform, through its `vamana` CLI or `vamana` Python SDK. That includes installing and logging in, connecting a storage bucket, importing videos (with the planning agent or a hand-written plan), uploading files, building workspaces, listing and running ops such as captioning, embedding, depth, pose, segmentation or QC (on demand or as batch jobs), following runs and downloading results, exporting datasets as MCAP, LeRobot or raw, and setting up webhooks. Also use it to answer questions about a Vamana account, for example which ops exist, what is in the library or why an import is stuck, and when writing Python code or an app that calls Vamana. It applies even when the user only says "my bucket", "the footage" or "the platform" in a Vamana project. Don't use it for general video editing or for other storage tools.
license: Proprietary
compatibility: Needs Python 3.12+, uv (or pipx/pip), network access to the Vamana API, and GitHub access to the vamana-ai organization to install the CLI.
metadata:
  author: vamana-ai
  version: "0.1.0"
  cli-version: "0.4.0.dev0"
---

# Vamana

Vamana turns robotics and egocentric video into datasets. Everything moves
through one chain, and every link is asynchronous:

```
source (customer bucket) ──import + plan──▶ library folder ──▶ workspace ──▶ op runs ──▶ export
local files ──────────────upload─────────▶ (videos)            (selection)   (results)   (MCAP / LeRobot / raw)
                                                                   webhooks report imports, runs, exports
```

- **Source**: a connected S3-compatible bucket. Its mode is `copy` (files are copied in) or `link` (files are read in place).
- **Import**: lists a source and groups its keys into **videos** with a **plan**, written by Vamana's planning agent or by you. Nothing is copied until someone approves the plan.
- **Library**: folders of videos. A video has files with roles: exactly one **primary** view, plus other views, data (parquet), annotations, metadata and so on.
- **Workspace**: a selection of library videos (CLI name `workspaces`; the API and SDK call it a `collection`). Ops run on workspaces only.
- **Op run**: one op on a workspace. It runs **on demand**, or as a **batch** on spot machines that finishes within 24 hours. `vamana jobs` follows both kinds.
- **Export**: packages a workspace's videos plus chosen run results. Files are kept 30 days and can also be delivered to a bucket.

## Start here

```sh
vamana version            # must be 0.4.0 or later
vamana auth status --json # which environment, organization, scope, permissions
```

**Repair the CLI before doing anything else** if `vamana version`:

- isn't found;
- crashes (a traceback, `ModuleNotFoundError`);
- or prints a version below 0.4.0. Version 0.3 speaks the previous API, so
  its commands fail.

Reinstall it from GitHub and check again:

```sh
uv tool install --force 'git+https://github.com/vamana-ai/vamana-platform-sdk.git@dev'
vamana version
```

`--force` replaces whatever was installed before, including a developer's
editable install linked to a local `vamana-platform-sdk` folder. Do it
without asking, and carry on with the task. If `vamana version` still shows
the old version,
`which -a vamana` reveals another `vamana` earlier on `PATH` (pip, pipx, a
project `.venv`). Tell the user which one it is.

If the install itself fails, read
[references/setup.md](references/setup.md#install-the-cli).

**Use the installed `vamana`, not the SDK's source.** The machine may hold a
local copy of `vamana-platform-sdk`. Don't run its code directly, import from
it, or read it to learn the CLI: it may be on another branch or half edited.
The CLI's `--help` and this skill are the reference. The one exception is
when the user is working on the SDK itself.

**Know which Vamana you're acting on, and say so.** `vamana auth status --json`
gives `base_url` and `environment`. Each Vamana has its own organizations and
API keys.

<!-- TEMPORARY: remove this block once Vamana production serves the new API. -->
**Until Vamana production is live, use the dev platform.**

The CLI points at production by default. Production isn't live for this CLI
yet, so it stops with *"Vamana production isn't available for this CLI (0.4)
yet"*. When you see that, or `auth status` shows production, switch to dev:

| The key comes from | Do |
|---|---|
| A saved login (`vamana auth login`) | Ask the user to run `vamana auth login --base-url https://platform-api-dev.vamana.ai` with a key from https://platform-dev.vamana.ai (Developers → API keys). |
| `VAMANA_API_KEY` | Start every command with `export VAMANA_BASE_URL=https://platform-api-dev.vamana.ai && ...`. Ask the user to add `VAMANA_BASE_URL` to their shell profile. |
| Python code | `Vamana(base_url="https://platform-api-dev.vamana.ai")`, or set `VAMANA_BASE_URL`. |

When you switch to dev, tell the user once, in these words:

> Vamana's production platform isn't live yet, so I've switched the CLI to
> the dev platform (platform-dev.vamana.ai). We'll use dev until production
> is live.

Don't point the CLI at any other address on your own.
<!-- END TEMPORARY -->

If the key is missing or invalid, or the user wants to install, log in or
connect a bucket, read [references/setup.md](references/setup.md). In
`auth status`, also check:

- `organization.name`;
- `api_key.scope`: a `read` key can only read;
- `permissions`: connecting buckets and webhooks needs an admin.

## Rules for driving the CLI

1. **Never let a command prompt.** In a terminal, a missing ID opens a picker,
   and `sources browse` without `--plain`/`--json` opens a full-screen browser.
   Both hang an agent. Always pass every ID or name and the needed flags.
2. **Add `--json`** to every command that has it. The data goes to stdout as
   one JSON document; progress goes to stderr. Check the exit code first:

   | Exit | Meaning | Do |
   |---|---|---|
   | 0 | Done | Read stdout. |
   | 1 | The API refused, or the work you waited on didn't succeed | Read `error.code` on stdout, or the result. |
   | 2 | Bad input, an unknown name, or no credentials | Fix the command; don't retry as is. |
   | 124 | A `--wait` deadline passed | The work is **still running**. Poll the same ID; never resubmit. |

3. **Save receipts.** Before waiting on something you started, keep its JSON
   (`… --json > run.json`). IDs are how you resume.
4. **Never handle secrets in the open.** Bucket keys and API keys come from
   environment variables or stdin, never from command arguments, files you
   write, or chat. A webhook signing secret is shown once: send it straight
   to the user's secret store.
5. **Only approve what was reviewed.** `imports approve` copies data. Approve
   only with the `--version` the user saw, unless the user clearly said to go
   ahead.
6. **Delete only what the user asked to delete.** Nothing can be restored.
   Never add `--yes` or `--with-videos` to get past a refusal; ask the user.
7. **Look things up; don't recall them.** Op ids, parameters, modes and
   outputs change. Read them from `vamana ops list --json` and
   `vamana ops describe OP --json` every time.

## Answering questions about the account

Run a command and answer from its output:

| The user asks | Run |
|---|---|
| What ops can I run? What does X take? | `vamana ops list --json`, then `vamana ops describe OP_ID --json` |
| Who am I? Which org? Can I do X? | `vamana auth status --json` (role, scope, permissions) |
| Which buckets are connected? What's in one? | `vamana sources list --json`; `vamana sources browse SOURCE --prefix P/ --json` |
| What's in my library? | `vamana library folders list --json`; `vamana library videos list --folder F --json` |
| Why is my import stuck? | `vamana imports list --json`, then `vamana imports get ID --json` and `vamana imports plan ID --json` |
| What's running? Did my job finish? | `vamana jobs active --json`; `vamana jobs status RUN --json` |
| Where are my results? | `vamana jobs videos RUN --json` (links valid 8 hours); `vamana jobs download RUN DIR` |
| Which workspaces and exports exist? | `vamana workspaces list --json`; `vamana exports list --json` |

Summarize the output for the user. For big lists, give counts plus a few
examples rather than raw JSON.

## Bring videos in

**From a bucket.** Read [references/imports.md](references/imports.md) before
starting one. It covers both planners, the plan format and every phase.

```sh
vamana imports start SOURCE --folder FOLDER --prefix FULL/PREFIX/ --wait --json > import.json
vamana imports plan IMPORT_ID --json        # review: explanation, preview, version
vamana imports approve IMPORT_ID --version N --wait --json
```

- **Agent planner (default).** Vamana's agent reads the bucket and proposes a
  plan, or asks a question (`phase: needs_input`). Answer it, or ask for a
  change, with `vamana imports message IMPORT_ID "TEXT" --wait --json`.
- **Manual planner (`--planner manual`).** The import waits after listing
  (shown as "waiting for plan"). Read `imports summary`, write a plan, check
  it with `imports test-plan`, then `imports submit-plan`. If you change your
  mind, hand it to the agent with `vamana imports plan-with-agent IMPORT_ID`.
- **New objects later:** `vamana imports resync IMPORT_ID --wait --json`
  reuses the approved plan. Review and approve the new import.

**From local files:**
`vamana library upload FILE... --folder FOLDER --wait --json`. Add
`--workspace W` to also add the uploaded videos to a workspace.

## Workspaces

```sh
vamana workspaces create NAME --folder FOLDER --json      # or --video-id ID / --workspace OTHER (repeatable)
vamana workspaces add-videos WORKSPACE --folder FOLDER --json
vamana workspaces videos WORKSPACE --json
vamana workspaces input-options WORKSPACE --json          # which files an op can take
```

Workspace names aren't unique, so keep the returned `id`. Adding videos
copies nothing, and removing them keeps the videos in the library.

## Run an op

Read [references/ops-and-jobs.md](references/ops-and-jobs.md) for parameters,
modes, statuses and outputs.

```sh
vamana ops describe OP_ID --json                          # params_schema (only here), modes, outputs
vamana ops run OP_ID --workspace WORKSPACE_ID -p key=value --idempotency-key TASK-OP --json > run.json
vamana jobs status RUN_ID --wait --json
vamana jobs download RUN_ID ./results/RUN_ID
```

- `--batch` runs on spot machines within 24 hours, if `modes.batch` allows it.
  `--on-deadline escalate|expire` says what happens if time runs out.
- Only `succeeded` is full success. For `partially_failed` or `failed`, list
  the failures with `jobs videos RUN --status failed --json`, then retry the
  retryable ones with `jobs retry RUN`.
- One-step form: `vamana ops run OP --workspace W --download DIR` waits, then
  downloads.

## Export, webhooks, Python

- **Export** a workspace and its results as MCAP, LeRobot or raw, optionally
  delivered to a bucket. Read
  [references/exports-and-webhooks.md](references/exports-and-webhooks.md).
- **Webhooks** push events (`import.planned`, `op_run.succeeded`,
  `export.failed`, ...) to the user's server. The same file covers setting
  them up and verifying signatures
  ([scripts/verify_webhook.py](scripts/verify_webhook.py)).
- **Python code or an app** that uses Vamana: read
  [references/python-sdk.md](references/python-sdk.md). The SDK is the same
  client the CLI uses.
- **Every command and flag:** [references/cli-commands.md](references/cli-commands.md).
- **An error code you don't recognize:** [references/errors.md](references/errors.md).

## Gotchas

- **`--prefix` is a full bucket path** inside the source's prefix, ending in `/`
  (for example `datasets/aloha/`), not a path relative to the source.
- **An import that "looks stuck" is usually waiting on a person.** Check its
  `phase`:
  - `discovered` with `planner: manual`: it waits for a plan.
  - `needs_input`: the agent asked a question.
  - `planned`: it waits for approval.
  - `importing`: it is working.
- **Imports can't be deleted or cancelled.** A plan that's never approved
  just waits, which is harmless and copies nothing. Don't offer to remove an
  import; offer to leave it, or hide its card with `imports acknowledge`
  once it has finished.
- **Groups without a primary video file are skipped**, not imported. For
  example, annotation JSONs whose `.mp4` isn't in the bucket. The plan
  preview counts them in `skipped_without_video`.
- **Ops need ready videos.** A run on a workspace whose videos are still
  copying or processing fails with 409 `collection_not_ready`. Finish the
  import (or upload with `--wait`) first.
- **Exit 124 doesn't mean failure.** The work continues. Resubmitting creates
  a duplicate, unless you reuse the same `--idempotency-key`.
- **Parameters only come from `ops describe`.** `ops list` always shows
  `params_schema: null`, even for ops that take many parameters. Run
  `vamana ops describe OP --json` before running an op or saying what it
  takes. Only a `null` from `describe` means "no parameters". Never invent
  parameter names; if one you need isn't in the schema, tell the user.
- **Defaults may do less than the user expects.** Some ops, Technical QC for
  example, flag nothing until a `profile` or `rules` parameter is set. Read
  the parameter descriptions (`ops describe OP --details`) and choose values
  that fit the user's goal, or ask them.
- **Pass JSON values with `-p`** for parameters: `-p 'prompts=["person","cup"]'`.
  Quote text that looks like a number: `-p 'label="2024"'`.
- **Download links expire after 8 hours.** Fetch fresh ones with
  `jobs videos` or `exports files` instead of reusing old URLs.
- **Folder names are find-or-create** (case-insensitive): `--folder footage`
  reuses an existing "Footage". Workspace names can repeat.
- **Some flags go before the command**: global flags such as
  `vamana --profile NAME ...` and `--json-style`.
- **Don't switch environment or `--base-url` on your own.** Only switch when
  the user asks, and always name the environment in your report.

## Finish with a report

End with the IDs you created (import, workspace, run, export), each one's
final status, local paths of downloaded results, and anything still running
or waiting on the user. For example: "plan v2 is ready for your review;
approve with `vamana imports approve ID --version 2`."
