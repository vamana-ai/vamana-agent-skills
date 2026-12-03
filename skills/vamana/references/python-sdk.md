# Python SDK

## Contents

- Install and connect
- Map from CLI to SDK
- Read the account
- Import from a bucket (agent and manual planner)
- Upload, workspace, run, results
- Export
- Errors and retries
- Building an app: patterns
- Method reference

The `vamana` package is the client the CLI is built on. It needs Python 3.12+
and is synchronous; models are Pydantic objects whose field names match the
API.

## Install and connect

```sh
uv add 'vamana @ git+https://github.com/vamana-ai/vamana-platform-sdk.git@dev'
```

```python
from vamana import Vamana

client = Vamana()                       # VAMANA_API_KEY, else the CLI's saved login
client = Vamana(api_key=key, base_url="https://platform-api-dev.vamana.ai", timeout=30.0, max_retries=3)
client = Vamana(profile="acme")         # a login saved with `vamana --profile acme auth login`

with Vamana() as client:                # closes the HTTP connections at the end
    ...
```

- **Address:** `Vamana()` targets Vamana production, which isn't live for
  this SDK yet. Until it is, pass `base_url="https://platform-api-dev.vamana.ai"` or set `VAMANA_BASE_URL`.
- **Credentials, in order:** `api_key=`, then `profile=`, then
  `VAMANA_API_KEY`, then the default saved login.
- **In an app,** read the key from the environment or a secret manager.
  Never hard-code it.

## Map from CLI to SDK

| CLI | SDK attribute | Note |
|---|---|---|
| `workspaces` | `client.collections` | The API calls workspaces "collections"; ids are the same. |
| `imports` | `client.ingests` | Upload batches are ingests too (`kind: "upload"`). |
| `ops run` (on demand) | `client.op_runs` | |
| `ops run --batch` | `client.op_batches` | |
| `jobs` | `client.jobs` | Either kind of run, looked up by id. |
| `library folders` / `library videos` | `client.folders` / `client.videos` | |

## Read the account

```python
me = client.me()
print(me.organization.name, me.role, me.api_key.scope, me.permissions)

for op in client.ops.list():
    print(op.id, op.name, op.categories, op.modes)
op = client.ops.get("qwen3-vl-caption")         # op.params_schema: JSON Schema or None

for source in client.sources.list():
    print(source.id, source.name, source.bucket, source.mode)
level = client.sources.browse(source.id, prefix="datasets/")   # one page; .next_cursor

folders = client.folders.list()                 # each has video_count
for video in client.videos.list(folder_id=folders[0].id):   # iterator, pages automatically
    print(video.id, video.name, video.primary_ready)   # ready to run ops on
```

## Import from a bucket

**Agent planner:**

```python
folder = client.folders.ensure("aloha")                       # find or create
ingest = client.ingests.start_import(source.id, folder_id=folder.id, prefixes=["datasets/aloha/"])
plan = client.wait_for_plan(ingest.id)          # returns at planned, needs_input, discovered or failed
while plan.phase == "needs_input":
    question = plan.messages[-1].text
    answer = ask_the_user(question)             # your app's way of asking
    client.ingests.send_message(ingest.id, answer)
    plan = client.wait_for_plan(ingest.id)
if plan.phase == "planned":
    show(plan.explanation, plan.preview)         # let a person review
    client.ingests.approve(ingest.id, plan.version)
    progress = client.wait_for_import(ingest.id, timeout=None)
    print(progress.phase, progress.failed_count)
```

**Manual planner:**

```python
ingest = client.ingests.start_import(source.id, folder_id=folder.id, planner="manual")
client.wait_for_discovery(ingest.id)
summary = client.ingests.summary(ingest.id)     # extensions, patterns (digits as #), sample keys
plan = {
    "video": "episode_{episode}",
    "files": [{"match": "datasets/aloha/{camera}/episode_{episode}.mp4", "role": "view",
               "label": "{camera}", "primary_when": {"capture": "camera", "equals": "cam_high"}}],
}
trial = client.ingests.test_plan(ingest.id, plan)   # raises ValidationError(code="invalid_plan") with .fields
print(trial.videos, trial.unmatched, trial.videos_without_primary)
client.ingests.submit_plan(ingest.id, plan, explanation="One video per episode; cam_high is primary.")
reviewed = client.wait_for_plan(ingest.id)
client.ingests.approve(ingest.id, reviewed.version)
# or hand it to the agent instead: client.ingests.plan_with_agent(ingest.id)
```

The plan format is in [imports.md](imports.md#plan-format).

## Upload, workspace, run, results

```python
result = client.upload(["a.mp4", "b.mp4"], folder_id=folder.id)   # raises UploadError naming failed files
client.wait_for_ingest(result["ingest"].id)

ws = client.collections.create("aloha v1", folder_ids=[folder.id])
client.ops.validate_params("qwen3-vl-caption", {"prompt": "Describe the task."})   # raises on bad params
run = client.op_runs.create(ws.id, "qwen3-vl-caption", name="captions v1",
                            params={"prompt": "Describe the task."},
                            idempotency_key="aloha-v1-captions")
# batch instead: client.op_batches.create(ws.id, op_id, name=..., on_deadline="escalate")
run = client.wait_for_run(run.id, timeout=3600)          # PollingTimeout if still going; the run continues
print(run.status, run.counts)
for v in client.jobs.videos(run.id):
    for out in v.outputs:                       # out.slot, out.key, out.bytes, out.url (valid 8 hours)
        print(v.video_id, v.status, out.slot, out.url)
```

To download outputs from Python, stream each `out.url` with `httpx`, writing
to `<video_id>/<slot>/<file name from out.key>`. That's the same layout
`vamana jobs download` uses.

## Export

```python
runs = client.exports.exportable_runs(ws.id)
export = client.exports.create(ws.id, name="aloha lerobot", format="lerobot",
                               op_run_ids=[run.id], params={"robot_type": "aloha"},
                               destination={"bucket_source_id": source.id, "prefix": "exports/"},  # optional
                               idempotency_key="aloha-v1-export")
export = client.wait_for_export(export.id)
if export.status == "succeeded":
    client.exports.download(export.id, "./dataset", skip_existing=True, workers=8)
```

## Errors and retries

```python
from vamana import (VamanaAPIError, ValidationError, AuthenticationError, PermissionDeniedError,
                    NotFoundError, ConflictError, RateLimitError, ServerError, PollingTimeout, UploadError)

try:
    client.ingests.approve(ingest_id, version)
except ConflictError as exc:          # 409/410
    if exc.code == "plan_changed":
        ...                           # re-read the plan and review again
except VamanaAPIError as exc:
    print(exc.status_code, exc.code, exc.message, exc.fields)
```

| Exception | HTTP | Typical `code` |
|---|---|---|
| `ValidationError` | 400, 422 | `validation_failed`, `invalid_plan`, `empty_selection`, `mode_unsupported` |
| `AuthenticationError` | 401 | `invalid_api_key` |
| `PermissionDeniedError` | 403 | `forbidden`, `insufficient_scope` |
| `NotFoundError` | 404 | `not_found`, `source_not_found`, `folder_not_found` |
| `ConflictError` | 409, 410 | `plan_changed`, `agent_busy`, `collection_not_ready`, `export_expired` |
| `RateLimitError` | 429 | `rate_limited` (`.retry_after` seconds) |
| `ServerError` | 5xx, or network failure (status 0) | `astra_unavailable`, `storage_unavailable` |

**What retries automatically:** reads, plus creates that carry an idempotency
key. They're retried on 408, 429, 5xx and network errors (`max_retries`,
with backoff). Other writes are sent once.

## Building an app: patterns

- **Wait for events, don't poll.** Subscribe a webhook (`client.webhooks.create(url, events)`)
  to `op_run.*`, `op_batch.*`, `export.*` and `import.*`, then fetch the full
  object by `data.id`. Verify signatures as described in
  [exports-and-webhooks.md](exports-and-webhooks.md#webhooks-receive-and-verify).
- **Make every create idempotent.** Pass `idempotency_key` to `op_runs.create`
  and `exports.create`, built from your own job id. Then a retry after a
  crash returns the same run instead of a second one.
- **Store ids, not names.** Workspace names can repeat.
- **Keep people in the loop.** Approving a plan copies data. Have a person
  approve imports unless the layout is known and fixed (a manual plan
  checked by `test_plan`).
- **Use a short timeout per request.** The default is 30 s, and long work is
  asynchronous anyway. Use the `wait_for_*` helpers with an explicit
  `timeout`, and handle `PollingTimeout` (it carries `.last_item`).

## Method reference

| Resource | Methods |
|---|---|
| `client` | `me()`, `verify_key()`, `upload(files, folder_id=)`, `wait_for_ingest`, `wait_for_discovery`, `wait_for_plan`, `wait_for_import`, `wait_for_run`, `wait_for_export` |
| `client.folders` | `list()`, `get(id)`, `find(name)`, `ensure(name)`, `create(name)`, `update(id, name=, description=)`, `delete(id)` |
| `client.videos` | `list(folder_id=, collection_id=, mine=, q=)`, `get(id)`, `collections(id)`, `delete(id)`, `delete_many(ids)` |
| `client.sources` | `list()`, `get(id)`, `resolve(name_or_id)`, `connect(name=, bucket=, endpoint=, region=, access_key=, secret_key=, prefix=, mode=)`, `update(id, ...)`, `delete(id)`, `browse(id, prefix=, cursor=)` |
| `client.ingests` | `start_import(source_id, folder_id=, prefixes=, planner=)`, `list(folder_id=, limit=)`, `get`, `summary`, `plan`, `send_message(id, text)`, `plan_with_agent`, `test_plan(id, plan)`, `submit_plan(id, plan, explanation=)`, `approve(id, version)`, `progress`, `retry`, `retry_copies`, `resync`, `acknowledge` |
| `client.collections` | `list(q=)`, `get`, `create(name, folder_ids=, collection_ids=, video_ids=)`, `update`, `delete`, `add_videos(id, ...)`, `remove_videos(id, video_ids)`, `videos(id)`, `summaries(ids)` |
| `client.ops` | `list()`, `get(id)`, `validate_params(op_id, params)` |
| `client.op_runs` / `client.op_batches` | `create(collection_id, op_id, name=, params=, input_role=, input_label=, on_deadline=, idempotency_key=)`, `list(collection_id=)`, `get`, `videos(id, status=)`, `cancel`, `retry`, `input_options(collection_id)` |
| `client.jobs` | `get`, `list(collection_id=, mode=, limit=)`, `videos(id, status=)`, `cancel`, `retry` (any run id) |
| `client.exports` | `create(collection_id, name=, format=, op_run_ids=, params=, input_role=, input_label=, destination=, idempotency_key=)`, `list(collection_id=)`, `get`, `exportable_runs(collection_id)`, `videos`, `files`, `download(id, dir, skip_existing=, workers=)`, `cancel`, `delete` |
| `client.webhooks` | `events()`, `list()`, `get`, `create(url, events, description=)`, `update(id, url=, events=, description=, enabled=)`, `delete`, `rotate_secret`, `test`, `deliveries`, `resend(id, delivery_id)` |
| `client.uploads` (low level) | `open_batch`, `start`, `sign_parts`, `complete`, `abort`, `upload` |
