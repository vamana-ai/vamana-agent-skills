# Every CLI command

Generated from `vamana <command> --help` (CLI 0.4.0.dev0). When in doubt, run
`vamana <command> --help`: it is the source of truth.

- **Most commands take `--json`.** `--wait` commands also take `--timeout SECONDS`
  (`0` means no limit).
- **`NAME_OR_ID` arguments** accept a name or a UUID. In a terminal, leaving
  one out opens a picker, which hangs an agent, so always pass it.
- **Global flags go before the command:** `vamana --profile NAME ...` and
  `vamana --json-style full|api ...`.

## Account

| Command | Does |
|---|---|
| `version` | The CLI/SDK version |
| `ping` | Is the key valid? |
| `auth login [--base-url URL] [--key-stdin]` | Check and save a key (hidden prompt, or one line on stdin) |
| `auth status [--json]` | Key, user, organization, role, scope, permissions |
| `auth logout` | Forget this profile's saved login (doesn't revoke the key) |

## Sources (buckets)

| Command | Does |
|---|---|
| `sources connect --name N --bucket B --endpoint URL --region R [--prefix P/] [--mode copy\|link]` | Check access and save it. Keys from `VAMANA_SOURCE_ACCESS_KEY` / `VAMANA_SOURCE_SECRET_KEY`. Admin. |
| `sources connect --config bucket.yaml` | The same, from YAML that names environment variables |
| `sources list` | Every source (keys are never returned) |
| `sources get SOURCE` | One source |
| `sources browse SOURCE --prefix P/ [--cursor C] --json` | One page of folders and files (`--plain` for text). Without either flag it opens a full-screen browser. |
| `sources activity SOURCE [--limit N]` | Imports from this source |
| `sources edit SOURCE [--name] [--mode] [--region] [--rotate-keys --access-key K --secret-key-env NAME\|--secret-key-stdin]` | Change a source |
| `sources delete SOURCE` | Remove it; refused while imported files still link to it |

## Library

| Command | Does |
|---|---|
| `library upload FILE... --folder F [--workspace W] [--wait] [--content-type T]` | Upload local videos (a folder name is found or created) |
| `library folders list` | Folders with video counts |
| `library folders create NAME [-d TEXT]` | Find or create a folder |
| `library folders get F` / `update F [--name] [--description] [--clear-description]` | |
| `library folders delete F [--with-videos --yes]` | Delete; `--with-videos` deletes its videos first |
| `library videos list [--folder F] [--workspace W] [--mine] [-q TEXT] [--limit N]` | Videos, newest first (`--limit 0` for all) |
| `library videos get VIDEO_ID` | A video with its files and download links |
| `library videos workspaces VIDEO_ID` | Which workspaces hold it |
| `library videos delete VIDEO_ID... [--yes]` | Delete up to 100 (all or none) |

## Imports

| Command | Does |
|---|---|
| `imports start SOURCE --folder F [--prefix P/ ...] [--planner agent\|manual] [--wait]` | List the bucket, then plan |
| `imports list [--source S] [--folder F] [--kind bucket\|upload] [--limit N]` | Imports and upload batches |
| `imports get ID [--wait]` | Phase, planner, counts, failure |
| `imports summary ID` | What the listing found: extensions, patterns, depths, sample keys |
| `imports plan ID [--wait] [--messages N]` | Plan, version, explanation, preview, conversation |
| `imports message ID "TEXT" [--wait]` | Answer the agent or ask for a change (`-` reads stdin) |
| `imports plan-with-agent ID [--wait]` | Hand a manual import that is waiting for a plan to the agent |
| `imports test-plan ID --plan-file plan.json` | Try a plan on up to 20,000 keys, saving nothing (exit 2 = invalid) |
| `imports submit-plan ID --plan-file plan.json [--explanation T] [--wait]` | Set the plan yourself |
| `imports approve ID --version N \| --yes [--wait]` | Approve: create the videos and copy or link the files |
| `imports progress ID [--wait]` | Copy batches and failed files |
| `imports retry ID` | Resume a failed listing |
| `imports retry-copies ID` | Copy the failed files again |
| `imports resync ID [--wait]` | List again, bring in only what is new (a new import) |
| `imports acknowledge ID` | Dismiss its card in the web app |

## Workspaces

| Command | Does |
|---|---|
| `workspaces create NAME [-d T] [--folder F ...] [--workspace W ...] [--video-id ID ...]` | Make a workspace from a selection (must hold at least one video) |
| `workspaces list [-q TEXT] [--limit N]` | Newest first |
| `workspaces get W` | With total size and duration |
| `workspaces summaries W...` | Size and duration of up to 100 |
| `workspaces update W [--name] [--description] [--clear-description]` | |
| `workspaces delete W` | Deletes it and its runs (running ones are cancelled); videos stay |
| `workspaces add-videos W [--folder F] [--from-workspace W2] [--video-id ID]` | Add videos (repeatable flags; existing ones are skipped) |
| `workspaces remove-videos W VIDEO_ID...` | Take out up to 1,000 |
| `workspaces videos W [--limit N]` | Its videos |
| `workspaces input-options W` | Which file roles and labels an op can take |

## Ops and jobs

| Command | Does |
|---|---|
| `ops list` | Every op with modes and outputs |
| `ops describe OP [--details]` | Parameters (`params_schema`), modes, outputs |
| `ops run OP --workspace W [-p k=v ...] [--params-file F] [--input-role R] [--input-label L] [--batch [--on-deadline escalate\|expire]] [--name N] [--idempotency-key K] [--wait\|--download DIR]` | Start a run |
| `jobs list [--workspace W] [--mode on_demand\|batch] [--status S] [--limit N\|--all]` | Runs of both kinds, newest first |
| `jobs active [--watch]` | Queued and running |
| `jobs status RUN [--wait]` | One run: status, counts, jobs |
| `jobs wait RUN` | Block; exit 0 only if it succeeded |
| `jobs videos RUN [--status S] [--limit N]` | Per video: status, error, outputs with 8-hour links |
| `jobs download RUN [DIR] [--skip-existing]` | Outputs as `<video id>/<slot>/<file>` |
| `jobs cancel RUN` / `jobs retry RUN` | Stop it / re-send the retryable failed videos |

## Exports

| Command | Does |
|---|---|
| `exports runs --workspace W` | Runs that can go in, per format |
| `exports create --workspace W --format mcap\|lerobot\|raw [--run RUN ...] [-p k=v] [--destination-source S --destination-prefix P] [--idempotency-key K] [--wait\|--download DIR]` | Start an export |
| `exports list [--workspace W]` / `exports get ID [--wait]` | |
| `exports videos ID [--status S]` / `exports files ID` | Per-video outcome / files with 8-hour links |
| `exports download ID [DIR] [--workers N] [--skip-existing]` | Download, keeping the paths |
| `exports cancel ID` / `exports delete ID [--yes]` | |

## Webhooks

| Command | Does |
|---|---|
| `webhooks events` | Event types |
| `webhooks create --url URL --event E [--event E2 ...] [--description T]` | Add an endpoint; prints the secret once. Admin. |
| `webhooks list` / `webhooks get ID` | (never the secret) |
| `webhooks update ID [--url] [--event ...] [--description] [--enable\|--disable]` | |
| `webhooks rotate-secret ID` | New secret, printed once |
| `webhooks test ID` | Send `webhook.test` |
| `webhooks deliveries ID [--limit N]` / `webhooks resend ID DELIVERY_ID` | |
| `webhooks delete ID [--yes]` | |

## Hidden aliases from 0.3

These still work: `collections` (for `workspaces`), `folders` (for
`library folders`), `upload` (for `library upload`), `library import` (for
`imports start`), `ops catalog` (for `ops list`) and `jobs get` (for
`jobs status`).

The old way of running ops directly on bucket keys
(`ops run --source/--key`) is gone. It now prints the import → workspace →
run steps instead.
