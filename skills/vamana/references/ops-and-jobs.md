# Ops and jobs: run, follow, collect

## Contents

- Find the op
- Pick the input file
- Pass parameters
- On demand or batch
- Submit safely
- Follow a run
- Get the results
- Fix failures

## Find the op

The catalog changes. Always read it live:

```sh
vamana ops list --json
vamana ops describe OP_ID --json        # add --details (without --json) for parameter explanations
```

Each op has:

- `id`, `name`, `summary`, `categories` (Captioning, Embedding, Depth
  Estimation, Pose Estimation, Segmentation, Transcoding, QC, Reasoning,
  Subtask Annotation...);
- `modes`: `{on_demand, batch, on_deadline: [...]}`;
- `input_formats`: video extensions such as `.mp4` and `.mov`;
- `outputs`: each with a `slot` and a `kind`;
- `params_schema`: a JSON Schema. Only `ops describe` returns it; `ops list`
  always shows `null`. A `null` from `ops describe` means no parameters;
- `deprecated`.

To choose an op for the user, match their goal against `summary` and
`categories`. Embeddings for search, captions for describing clips, and QC
for finding bad footage are typical matches. If several fit, name the
options with their differences and let the user choose.

## Pick the input file

An op runs on one file of each video. By default that's the primary.

```sh
vamana workspaces input-options WORKSPACE --json   # [{role, label, videos, ready}]
```

Use `--input-role view --input-label wrist` to run on another camera. Videos
without that file are skipped (`skipped_count` on the run).

## Pass parameters

- **Use the op's names.** Read them from `params_schema`: its `properties`,
  `required`, `enum`, `default`, and `$defs` for nested types. Leave out
  anything that should keep its default.
- **`-p key=value`** sets one parameter; repeat it for more. Values are read
  as JSON where possible:
  - `-p temperature=0.2`
  - `-p 'prompts=["person","cup"]'`
  - `-p 'json_schema={"type":"object"}'`
- **Quote text that looks like a number or JSON**, for example
  `-p 'label="2024"'`.
- **Larger objects:** use `--params-file params.json`, or `-` to read stdin.
  A `-p` overrides the matching top-level key from the file.
- **The CLI checks parameters against the schema before submitting.** A bad
  one exits 2 with the reason.
- **Never invent a parameter.** If what the user wants isn't in the schema,
  say so.

## On demand or batch

| | On demand (default) | Batch (`--batch`) |
|---|---|---|
| Starts | Right away | Queued on spot machines |
| Finishes | As soon as it can | Within 24 hours |
| Good for | Small workspaces, trying settings, anything urgent | Large workspaces, overnight jobs, lower cost |
| Needs | `modes.on_demand` | `modes.batch` |

`--on-deadline` decides what happens to a batch that isn't done by its
deadline:

- **`escalate`** (the default): it finishes on on-demand machines.
- **`expire`**: it stops, and its status becomes `expired`.

Use only values listed in `modes.on_deadline`. An unsupported mode is
rejected with 422 `mode_unsupported`.

## Submit safely

```sh
vamana ops run OP_ID --workspace WORKSPACE_ID --name "captions v1" \
  -p prompt="Describe the manipulation task." \
  --idempotency-key "$TASK_ID-OP_ID" --json > run.json
```

- **One run is one op on one workspace.** For several ops, submit one run
  each.
- **`--idempotency-key`:** sending the same key again returns the same run
  instead of starting a second one. Use it for anything a script may re-run.
- **Lost the receipt?** Check `vamana jobs list --workspace WORKSPACE_ID --json`
  before submitting again.
- **The workspace's videos must be ready.** Otherwise you get 409
  `collection_not_ready`; wait for the import or upload to finish.
- **422 `collection_empty`:** the workspace has no videos with the chosen
  input file.

## Follow a run

```sh
vamana jobs status RUN_ID --json               # one look
vamana jobs status RUN_ID --wait --json        # block; default timeout 30 min, --timeout 0 = no limit
vamana jobs wait RUN_ID                        # block; exit 0 only if it succeeded
vamana jobs active --json                      # everything queued or running
vamana jobs list --workspace W --mode batch --status failed --json
```

A run has:

- `status`: `pending`, `running`, `succeeded`, `partially_failed`, `failed`,
  `cancelled` or `expired`;
- `counts`: videos by status;
- `video_count`, `skipped_count`, `error`, `params`, `input`, `mode`.

The terminal statuses are `succeeded`, `partially_failed`, `failed`,
`cancelled` and `expired`. Exit 124 on `--wait` means the run is still going.

`jobs` works for both on-demand and batch runs, whichever kind the id is.

## Get the results

```sh
vamana jobs videos RUN_ID --json               # per video: status, error, outputs [{slot, key, bytes, url}]
vamana jobs download RUN_ID ./results/RUN_ID   # files as <video id>/<slot>/<file>
vamana jobs download RUN_ID ./results/RUN_ID --skip-existing   # resume
```

- **Folder names are video ids.** `jobs videos RUN --json` gives each
  `video_id` with its `name`. The ids inside an op's report files may be
  *file* ids, which are a different thing.
- **Output names:** the `slot` names match the op's `outputs`, for example
  `captions`, `embeddings`, `masks`, `depth` or `report`.
- **File formats:** JSON or parquet, mostly. Open one before describing its
  contents to the user.
- **Links:** `url` is a signed link valid for 8 hours.
- **Packaged datasets** with videos plus results (MCAP, LeRobot) come from an
  export, not a download. See
  [exports-and-webhooks.md](exports-and-webhooks.md).

## Fix failures

```sh
vamana jobs videos RUN_ID --status failed --json   # error_code, error_message, retryable
vamana jobs retry RUN_ID --json                    # re-sends only the retryable failures
vamana jobs cancel RUN_ID --json                   # stop a run; unfinished videos are cancelled
```

- **Not retryable:** often a bad input file or an unsupported format. Report
  `error_message` per video instead of retrying.
- **409 `run_finished`:** you tried to cancel a run that has already ended.
- **409 `not_retryable` or `nothing_to_retry`:** there is nothing left to
  resend.
