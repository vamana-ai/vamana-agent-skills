# Exports and webhooks

## Contents

- Choose a format
- Create an export
- Follow and download
- Deliver to a bucket
- Webhooks: set up
- Webhooks: receive and verify
- Webhooks: debug

## Choose a format

| Format | What you get | Typical use |
|---|---|---|
| `mcap` | One `.mcap` per video: the video plus chosen results as messages | Inspecting in Foxglove |
| `lerobot` | One LeRobot v3 dataset for the whole workspace | Training robot policies |
| `raw` | `manifest.jsonl` listing every video and result, plus one `<op>.jsonl` per op with its JSON results inline. Files aren't copied; the manifest points at them. | Your own pipeline |

**Which results can go in:** MCAP and LeRobot hold only results they have a
place for, such as captions, embeddings, masks, detections, depth and hand
keypoints. Raw holds anything. To see which of a workspace's runs fit each
format:

```sh
vamana exports runs --workspace WORKSPACE --json   # per run: op, status, slots, exportable slots per format
```

Only finished runs can be exported, with at most one run per op and up to 20
runs in total.

**Format parameters** (`-p key=value`):

- **mcap:** `include_video` (true/false) and `video_transcode`.
- **lerobot:** `camera_key`, `robot_type` (for example `so100`) and
  `default_task` (the task text for episodes).

## Create an export

```sh
vamana exports create --workspace WORKSPACE --format lerobot \
  --run RUN_ID --run OTHER_RUN_ID -p robot_type=so100 \
  --name "pick-place v1" --idempotency-key "$TASK_ID-export" --json > export.json
```

- **`--input-role` / `--input-label`** choose which file of each video goes
  in. The default is the primary.
- **Exports always run on demand.**
- **422 `nothing_to_export`:** none of the chosen results fit the format, and
  there are no videos either. Check `exports runs`.

## Follow and download

```sh
vamana exports get EXPORT_ID --wait --json        # status, counts, manifest link, LeRobot stats
vamana exports videos EXPORT_ID --status failed --json
vamana exports files EXPORT_ID --json              # paths with 8-hour links
vamana exports download EXPORT_ID ./export --workers 8   # keeps the paths; --skip-existing resumes
```

- **One step:** `exports create ... --download DIR` waits for the export and
  downloads it.
- **Statuses:** `pending`, `running`, `succeeded`, `partially_failed`,
  `failed` and `cancelled`.
- **Our copy is deleted 30 days after the export ends.** After that,
  downloading gives 410 `export_expired`.
- **409 `export_not_ready`:** it is still running; wait for it.
- **Stop or remove one:** `vamana exports cancel EXPORT_ID`. Delete our copy
  with `vamana exports delete EXPORT_ID --yes`, but only when the user asked.
  A destination bucket is never touched.

## Deliver to a bucket

```sh
vamana exports create --workspace W --format mcap --destination-source SOURCE \
  --destination-prefix exports/mcap/ --json
```

- **Where files land:** under `<source prefix>/<destination prefix>/<export id>/`
  in the customer's bucket, as well as in our copy.
- **The source's keys need write access** (`s3:PutObject`). If they don't,
  the export is refused with 422 `destination_not_writable`. Either connect
  the bucket with writable keys, or rotate them with `vamana sources edit
  SOURCE --rotate-keys`.

## Webhooks: set up

This needs `manage_webhooks` (an admin key).

```sh
vamana webhooks events --json        # the event types
vamana webhooks create --url https://example.com/hooks/vamana \
  --event op_run.succeeded --event op_run.failed --event export.succeeded \
  --description "results pipeline" --json
```

- **The URL** must be `https` and reachable from the internet.
- **`--event '*'`** subscribes to every event.
- **The `secret` (`whsec_...`) is in the response once.** Store it directly
  in the user's secret manager, or as an environment variable of their
  service. Never print it in chat or write it to the repo.
- **Lost the secret?** Run `vamana webhooks rotate-secret ID --json`. The new
  one takes effect immediately.

The events:

- `import.planned`, `import.needs_input`, `import.completed`, `import.failed`;
- `op_run.succeeded`, `op_run.partially_failed`, `op_run.failed`,
  `op_run.cancelled`;
- `op_batch.*` for batch runs: the same four plus `op_batch.expired`;
- `export.succeeded`, `export.partially_failed`, `export.failed`,
  `export.cancelled`;
- `webhook.test`, sent only by `webhooks test`.

## Webhooks: receive and verify

Every delivery is a `POST` with a JSON body:

```json
{"id": "evt…", "type": "op_run.succeeded", "created_at": "2026-12-02T10:00:00Z",
 "data": {"id": "RUN_ID", "mode": "on_demand", "op_id": "…", "collection_id": "…", "status": "succeeded", "video_count": 12, "skipped_count": 0, "error": null, "completed_at": "…"}}
```

- **What `data` holds:**
  - **imports:** `id`, `phase`, `planner`, `plan_version`, `failure_reason`,
    `folder_id`, `bucket_source_id`;
  - **exports:** `id`, `name`, `format`, `collection_id`, `status`, `error`,
    counts, `completed_at`, `expires_at`.
- **Signing** follows [Standard Webhooks](https://www.standardwebhooks.com/).
  Each delivery has three headers: `webhook-id`, `webhook-timestamp` (Unix
  seconds) and `webhook-signature`. The signature header holds
  `v1,<base64 HMAC-SHA256>` of `"{id}.{timestamp}.{raw body}"`, keyed with
  the base64-decoded part of the secret after `whsec_`.
- **Delivery is at least once.** Deduplicate on `webhook-id`.
- **Answer quickly.** Return any 2xx in a few seconds and do the work
  afterwards.
- **Retries:** failed deliveries are retried for about two days. After 50
  failures in a row, the endpoint is disabled; turn it back on with
  `webhooks update ID --enable`.

Verify with any Standard Webhooks library (`standardwebhooks` for Python or
JS), or with the bundled script. It uses only the standard library, so you
can copy its function into the user's app:

```sh
python3 scripts/verify_webhook.py --secret-env VAMANA_WEBHOOK_SECRET \
  --id "$ID" --timestamp "$TS" --signature "$SIG" --body-file body.json
# exit 0 valid, 1 invalid or too old, 2 bad usage
```

When building a receiver, verify against the **raw request body bytes**, not
re-serialized JSON. Reject timestamps more than 5 minutes from now.

## Webhooks: debug

```sh
vamana webhooks test ENDPOINT_ID --json               # sends webhook.test
vamana webhooks deliveries ENDPOINT_ID --json         # status, attempts, last response (kept 30 days)
vamana webhooks resend ENDPOINT_ID DELIVERY_ID --json # same webhook-id again
vamana webhooks update ENDPOINT_ID --disable          # pause; --enable resumes and resets failures
```
