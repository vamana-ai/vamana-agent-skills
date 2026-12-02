# Imports: from a bucket into the library

## Contents

- Phases
- Start an import
- Agent planner
- Manual planner
- Plan format
- Long recordings with many episodes
- Review and approve
- Failures, retries, re-sync
- Uploads from local files

## Phases

`vamana imports get ID --json` shows:

- `status`: `in_progress`, `completed` or `failed`;
- `phase`;
- `planner`: `agent` or `manual`;
- `objects_found`, `bytes_found`, file counts, and `failure_reason`.

| phase | What is happening | Who acts |
|---|---|---|
| `discovering` | Listing the bucket (1,000 keys per step) | wait |
| `discovered` + `planner: agent` | About to plan | wait |
| `discovered` + `planner: manual` | **Waiting for a plan** (the app shows "Waiting for plan") | you: submit a plan, or `plan-with-agent` |
| `planning` | The agent is working out the plan | wait |
| `needs_input` | The agent asked a question (the last entry in `messages`) | the user: `imports message` |
| `applying_plan` | The plan is being applied to every key to build the preview | wait |
| `planned` | A plan version is ready for review | the user: review, then `imports approve` |
| `importing` | Creating videos and copying or linking files | wait (`imports progress`) |
| `imported` | Done. Check failed copies in `imports progress` | — |
| `failed` | See `failure_reason` | depends, see below |

## Start an import

```sh
vamana imports start SOURCE --folder FOLDER [--prefix FULL/PREFIX/ ...] [--planner agent|manual] --wait --json > import.json
```

- **`SOURCE`:** the source name or id, from `vamana sources list --json`.
- **`--folder`:** found by name or created (case-insensitive).
- **`--prefix`:** a full bucket path inside the source's prefix, ending in
  `/`. You can repeat it up to 100 times. Leave it off to import the whole
  source. Check paths first with
  `vamana sources browse SOURCE --prefix ... --json`.
- **`--wait`:** with the agent, it returns once the plan needs someone
  (`planned`, `needs_input` or `failed`). With a manual planner, it returns
  once the listing is done.
- **409 `import_in_progress`:** the source is already being listed. Follow
  that import instead (`vamana sources activity SOURCE --json`).

## Agent planner

This is the default. Vamana's agent reads the listing summary and looks
inside small files, such as `info.json`, READMEs and parquet headers, in a
sandbox. It tries plans, then submits one with a short explanation. It
handles most layouts, including LeRobot datasets and long multi-episode
recordings.

1. `vamana imports plan IMPORT_ID --json`
   - `phase: planned`: show the user the plan (next section).
   - `phase: needs_input`: show the agent's question, the last entry in
     `messages`, and relay the user's answer:
     `vamana imports message IMPORT_ID "the wrist camera is primary" --wait --json`
   - `phase: failed`: `agent_error` or `agent_gave_up`. Send a message
     describing the layout; that restarts the agent. Or switch to a manual plan
     with `submit-plan`.
2. Ask for changes the same way, by message. Each new plan is a new `version`.
3. Approve the version the user reviewed.

## Manual planner

Use it when the caller already knows the layout, or must control it exactly.

1. `vamana imports start SOURCE --folder F --planner manual --wait --json`
2. `vamana imports summary IMPORT_ID --json` shows:
   - extensions with counts;
   - key `patterns`, each with digits shown as `#`, a count and an example key;
   - key depths and sample keys.
3. Write `plan.json` (format below).
4. `vamana imports test-plan IMPORT_ID --plan-file plan.json --json` tries the
   plan on up to 20,000 keys and saves nothing. It reports `videos`,
   `files_by_role`, `dataset`, `ignored`, `unmatched`, `unmatched_examples`,
   `videos_without_primary` and `videos_with_several_primaries`. A broken plan
   exits 2 with code `invalid_plan`, and every problem is listed in
   `error.fields.plan`.
5. Repeat until:
   - `unmatched` holds only what should be left out;
   - `videos_without_primary` is 0 (unless those videos are meant to be
     skipped);
   - `videos_with_several_primaries` is 0.
6. `vamana imports submit-plan IMPORT_ID --plan-file plan.json --explanation "One video per clip; the ego camera mp4 is primary." --wait --json`
7. Review and approve as below.

Changed your mind? `vamana imports plan-with-agent IMPORT_ID --wait --json`
hands the import to the agent. This only works while it is still waiting for
a plan; otherwise you get 409 `not_waiting_for_plan`. You can also
`submit-plan` over an agent's plan at any time it isn't busy (409
`agent_busy` while it works).

## Plan format

```json
{
  "video": "episode_{episode}",
  "files": [
    {"match": "data/videos/{camera}/episode_{episode}.mp4", "role": "view",
     "label": "{camera}", "primary_when": {"capture": "camera", "equals": "front"}},
    {"match": "data/parquet/episode_{episode}.parquet", "role": "data"}
  ],
  "dataset_files": ["data/meta/**"],
  "ignore": ["**/.DS_Store"]
}
```

- **Patterns match whole keys**, including the bucket path. In a pattern:
  - `{name}` captures part of one path segment;
  - `*` or `{*}` matches part of one segment;
  - `**` matches any number of segments.
- **`video`** is a template built from the captures. Every file whose
  template gives the same name joins that video, so the name must identify
  exactly one recording.
- **`files`** are rules, tried in order: a key goes to the first rule it
  matches. Each rule needs `match` and `role`.
  - `role` is one of `view`, `data`, `metadata`, `annotation`, `thumbnail`,
    `encoding` or `other`.
  - `label` names a view, for example `"{camera}"`.
- **Exactly one primary file per video.** Mark it with `"primary": true` on
  its rule, or with `"primary_when": {"capture": NAME, "equals": VALUE}`. The
  primary must be the video's main video stream. A video with no primary file
  is skipped (`skipped_without_video` in the preview).
- **`dataset_files`** describe the whole dataset (README, `meta/info.json`).
  **`ignore`** is junk. Both are lists of patterns without captures.
- **Unmatched keys are not imported.**

A real plan the agent wrote for an egocentric dataset:

```json
{
  "video": "{factory}_{worker}_{clip}",
  "files": [
    {"match": "ego-dataset/factories/{factory}/workers/{worker}/videos/{clip}.mp4",
     "role": "view", "label": "ego", "primary": true},
    {"match": "ego-dataset/factories/{factory}/workers/{worker}/metadata/{clip}_annotations.json",
     "role": "annotation"}
  ],
  "dataset_files": ["ego-dataset/metadata/dataset_info.json"]
}
```

## Long recordings with many episodes

Some datasets keep many episodes back to back in one long video per camera,
and record each episode's start and end somewhere. LeRobot v3 and session
recordings with marker tables work this way. The plan then carries:

```json
{"episodes": {"script": "<python that prints every episode's time ranges>", "primary": "front"},
 "dataset_files": ["videos/**", "meta/**", "data/**"]}
```

The script prints one JSON object:

```json
{"episodes": [{"episode": 0, "views": [{"camera": "front", "path": "<full key of the long video>", "from": 0.0, "to": 31.2}]}]}
```

`from` and `to` are seconds within that video, and every `path` must be a
key the plan imports (usually through `dataset_files`). Each episode becomes
its own video, cut per camera when the import runs.

**Use the agent planner for these.** `test-plan` doesn't run the script, so a
manual plan's episodes can't be checked before approving. The agent writes
and tests the script in its sandbox first.

## Review and approve

`vamana imports plan IMPORT_ID --json` returns `version`, `plan`,
`explanation`, `messages`, and a `preview` with:

- `videos`: how many videos will be created;
- `files_by_role`;
- `objects`: counts and bytes per outcome (file, dataset, ignored, unmatched);
- `unmatched_examples`;
- `videos_without_primary` and `videos_with_several_primaries`;
- `skipped_without_video`;
- `examples`: a few videos with their files and roles;
- `episodes`, when the plan has episodes.

Show the user how many videos will be created, from which files, and what is
left out. Then:

```sh
vamana imports approve IMPORT_ID --version N --wait --json
```

- **409 `plan_changed`:** a newer version exists. Review it again.
- **`--yes`** approves the current version without `--version`. Use it only
  when the user said to approve whatever the plan is.
- **With `--wait`**, the result is the import's progress. Exit 1 means some
  files failed to copy (see `failed_examples`).

## Failures, retries, re-sync

| Situation | Command |
|---|---|
| Listing failed (bad keys, network); fix the source, then | `vamana imports retry IMPORT_ID --json` |
| Some files failed to copy after import | `vamana imports progress IMPORT_ID --json`, then `vamana imports retry-copies IMPORT_ID --json` |
| New objects appeared in the bucket later | `vamana imports resync IMPORT_ID --wait --json`, then review and approve the new import |
| Hide a finished import's card in the web app | `vamana imports acknowledge ID --json` |

- **What `resync` does:** it starts a new import on the same line and reuses
  the last approved plan and the agent's conversation. Keys already imported
  are skipped, changed ones are counted (our copy is kept), and missing ones
  are reported. If nothing is new, it finishes immediately.
- **`too_many_objects`:** over 100,000,000 keys. Import narrower prefixes.

## Uploads from local files

```sh
vamana library upload a.mp4 b.mov --folder FOLDER [--workspace W] --wait --json
```

- **How files go up:** each file is sent in parts straight to storage, with
  retries.
- **Batches:** all files of one command form an upload batch, which also
  shows in `imports list --kind upload`.
- **If a file fails:** it is dropped, the rest still upload, and the command
  exits 1 naming the failed files. Upload those again in a new command.
- **Accepted types:** video files (`video/*`, guessed from the extension;
  override with `--content-type`).
- **Each file becomes one video**, with that file as its primary. Files that
  belong together (several cameras, parquet data) should come in through a
  bucket import with a plan.
