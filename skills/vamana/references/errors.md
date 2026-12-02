# Errors

## Contents

- How a failure looks
- By code

## How a failure looks

- **CLI with `--json`:** stdout gets
  `{"error": {"type", "message", "status", "code", "fields"?}}`, and stderr
  gets a one-line `Error: ...`.
- **Exit codes:**
  - 1: the API refused, or the work didn't succeed;
  - 2: bad input, an unknown name, or no credentials;
  - 124: a `--wait` timed out, and the work is still running.
- **SDK:** a `VamanaAPIError` subclass with `.status_code`, `.code`,
  `.message` and `.fields`.

Branch on `code`, not on the message text.

## By code

| HTTP | Code | Meaning | Do |
|---|---|---|---|
| 401 | `invalid_api_key` | The key is wrong, revoked, expired, or its creator left the org | Stop. Ask the user for a valid key (see setup.md). |
| 403 | `insufficient_scope` | A read-only key tried to change something | Ask for a full-scope key. |
| 403 | `forbidden` | The user's role lacks the permission | Name the permission (`auth status` lists them); ask an admin. |
| 429 | `rate_limited` | Over 600 requests per minute | Already retried. Poll less often (use `--wait`, not loops). |
| 400 | `bad_idempotency_key` | The key must be 1–255 characters | Fix it. |
| 404 | `not_found`, `source_not_found`, `folder_not_found`, `ingest_not_found`, `op_not_found` | Wrong id, or it belongs to another org | Re-list, and check the profile and org. |
| 409 | `import_in_progress` | That source is already being listed | Follow the running import (`sources activity`). |
| 409 | `agent_busy` | The planning agent is working | `imports plan ID --wait`, then try again. |
| 409 | `not_waiting_for_plan` | `plan-with-agent` on an import that isn't waiting for a manual plan | Check its phase. |
| 409 | `plan_changed` | The plan has a newer version than the one approved | Review the new version, then approve it. |
| 409 | `not_planned`, `not_discovered`, `not_imported`, `not_failed` | The command doesn't fit the import's phase | `imports get ID`, then pick the right command. |
| 409 | `nothing_to_retry`, `not_retryable` | No failed items to resend | Nothing to do; report the failures. |
| 409 | `collection_not_ready` | Workspace videos are still copying or processing | Finish the import or upload (`--wait`), then submit. |
| 409 | `run_in_progress` | The same run is already going | Follow it. |
| 409 | `run_finished` | Cancelling a run that has already ended | Nothing to do. |
| 409 | `export_not_ready` / 410 `export_expired` | Still running / files removed after 30 days | Wait / export again. |
| 409 | `export_finished` | Cancelling an export that has ended | Nothing to do. |
| 409 | `folder_not_empty` | Deleting a folder that has videos | Ask the user before using `--with-videos --yes`. |
| 409 | `source_in_use` | Deleting a source that imported files still link to | Keep it, or delete those videos first if the user asks. |
| 409 | `source_removed` | The import's source was deleted | Reconnect the bucket and start a new import. |
| 409 | `ingest_full`, `ingest_closed`, `upload_not_open`, `parts_missing` | Upload batch problems | Start a fresh `library upload`. |
| 422 | `validation_failed` | Bad fields | Fix what `fields` names. |
| 422 | `invalid_plan` | The plan is broken | Fix every entry of `fields.plan`, then `test-plan` again. |
| 422 | `prefix_outside_source` | `--prefix` isn't inside the source's prefix | Use the full bucket path under the source prefix. |
| 422 | `empty_selection` | The workspace selection has no videos | Pick folders or videos that have some. |
| 422 | `collection_empty` | No videos in the workspace have the chosen input file | Check `workspaces input-options`. |
| 422 | `mode_unsupported` / `op_unsupported` | The op lacks that mode, or doesn't run on videos | Check `ops describe` → `modes`. |
| 422 | `nothing_to_import` | The plan matches no videos | Fix the plan. |
| 422 | `nothing_to_export`, `run_not_finished`, `duplicate_op`, `slot_taken` | Bad export selection | Check `exports runs`: finished runs only, one per op. |
| 422 | `destination_not_writable` | The export bucket's keys can't write | Rotate to writable keys (`sources edit --rotate-keys`). |
| 409 | `credentials_unreadable` | The source's stored keys can't be read | Enter them again: `sources edit SOURCE --rotate-keys` (admin). |
| 422 | `invalid_cursor` | A stale page cursor | Start listing again. |
| 502/503 | `storage_unavailable`, `astra_unavailable`, `copier_not_configured`, `sources_unavailable` | A platform dependency is down | Already retried. Try again later, and tell the user it's on Vamana's side. |

An import or run that ends in `failed` shows `failure_reason` or `error`:

| Reason | Meaning |
|---|---|
| `too_many_objects` | Over 100,000,000 keys; use narrower prefixes |
| `episodes_not_read` | The plan's episodes script failed at import time; the import stopped. Ask the agent for a new plan (`imports message`), then approve again |
| a listing error (e.g. access denied) | The bucket refused the listing; fix the source's keys or region, then `imports retry` |
| `agent_error` | The planning agent hit an error; send a message to retry |
| `agent_gave_up` | The agent couldn't group the files; describe the layout in a message, or submit a manual plan |
