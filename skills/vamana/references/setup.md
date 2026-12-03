# Setup: install, log in, connect a bucket

## Contents

- Install the CLI
- Use the SDK in a Python project
- Get an API key
- Log in
- Profiles and the API address
- Roles and permissions
- Connect a bucket
- Change or remove a source

## Install the CLI

Prerequisites:

- Python 3.12+ and [uv](https://docs.astral.sh/uv/).
- GitHub access to the `vamana-ai` organization. The package installs from
  the internal repository `vamana-ai/vamana-platform-sdk`, branch `dev`.

```sh
uv tool install --force 'git+https://github.com/vamana-ai/vamana-platform-sdk.git@dev'
vamana version          # 0.4.0.dev0 or later
```

- **Without uv:** `pipx install 'git+https://github.com/vamana-ai/vamana-platform-sdk.git@dev'`.
- **Upgrade:** run the same `uv tool install --force ...` again.
- **`Repository not found`, `could not read Username`, or an auth prompt:** the user's git has no access
  to `vamana-ai`. They need to be added to the organization, or to run
  `gh auth login`. Report this; don't look for another source.
- **Never install the unrelated `vamana` package from PyPI.**

### Fix a broken or old install

If `vamana version` crashes, prints below 0.4.0, or `vamana imports --help`
says there's no such command, first see what is installed:

```sh
which -a vamana                                        # the first one is what runs
uv tool list --show-version-specifiers | grep vamana
#   vamana v0.4.x [required: git+https://github.com/vamana-ai/vamana-platform-sdk.git@dev]   ← from GitHub
#   vamana v0.3.1 [required: file:///…/vamana-platform-sdk]                                ← a local folder (a developer's)
```

Then run the install command above again. `--force` replaces it, whether it
came from GitHub, an old 0.3 install, or a local (editable) folder.

If `vamana version` still shows the old version afterwards, another
`vamana` comes first on `PATH` (pip, pipx, a project `.venv`). Tell the
user which one, and uninstall nothing without asking.

**Note for SDK developers:** keep the global `vamana` installed from
GitHub, and run your work in progress with `uv run vamana` inside your
checkout. A global editable install follows whatever branch the folder is on,
and that's how agents and scripts end up running half-finished code.

## Use the SDK in a Python project

```sh
uv add 'vamana @ git+https://github.com/vamana-ai/vamana-platform-sdk.git@dev'
# or: pip install 'vamana @ git+https://github.com/vamana-ai/vamana-platform-sdk.git@dev'
```

Then read [python-sdk.md](python-sdk.md).

## Get an API key

API keys belong to one organization and act as the user who made them.

- **Where:** in the web app (https://platform-dev.vamana.ai), **Developers →
  API keys → Create key**. Only owners and admins can create keys.
- **Scope:** **Full** (read and write), or **Read only**, which allows GET
  requests only (403 `insufficient_scope` on anything else).
- **Expiry:** optional.
- **Format:** keys look like `vmn_...`.
- **Shown once:** the key is shown only at creation. It stops working if
  revoked, if it expires, or if its creator leaves the organization.
- **Rate limit:** 600 requests per minute per key (429 `rate_limited`, with
  `Retry-After`).

An agent can't create keys. Ask the user to create one.

## Log in

Pick whichever fits. Credentials are looked up in this order: an `api_key=`
argument (SDK), a `--profile` login, `VAMANA_API_KEY`, then the default
saved login.

```sh
# The user runs this in their own terminal (the prompt hides the key):
vamana auth login

# Non-interactive, from an environment variable that already holds the key:
printenv VAMANA_API_KEY | vamana auth login --key-stdin

# Or don't save anything: every command reads VAMANA_API_KEY.
export VAMANA_API_KEY=...   # set by the user, e.g. from their secret manager

vamana auth status --json   # check: organization, role, scope, permissions
vamana auth logout          # forgets the saved login; doesn't revoke the key
```

Never ask the user to paste a key into the chat, and never write one into a
file in the project. The CLI does not read `.env` files.

## Which Vamana

| | API address | Web app | Status |
|---|---|---|---|
| Production (the CLI's default) | `https://platform-api.vamana.ai` | https://platform.vamana.ai | Not live for CLI 0.4 yet. The CLI stops with a message instead of sending anything. |
| Dev | `https://platform-api-dev.vamana.ai` | https://platform-dev.vamana.ai | **Use this until production is live** (see "Until Vamana production is live" in SKILL.md). |

- **Choosing one:** by address only. Use `vamana auth login --base-url URL`,
  `VAMANA_BASE_URL`, or `Vamana(base_url=URL)`. There are no environment
  names.
- **Seeing which one is in use:** `vamana auth status` (`base_url` and
  `environment` in `--json`).
- **Keys don't cross over.** Each Vamana has its own organizations and API
  keys, so a dev key doesn't work on production.
- **To keep both,** use profiles:
  `vamana --profile dev auth login --base-url https://platform-api-dev.vamana.ai`, then
  `vamana --profile dev ...`.

## Profiles and the API address

- **Profiles** keep several logins, for example two organizations:
  - log in with `vamana --profile acme auth login`;
  - use it with `vamana --profile acme ...`, or set `VAMANA_PROFILE=acme`;
  - in the SDK, pass `Vamana(profile="acme")`.
- **API address:** the default is Vamana production (`https://platform-api.vamana.ai`).
  - Override it with `vamana auth login --base-url URL`,
    `VAMANA_BASE_URL`, or `Vamana(base_url=...)`.
  - A saved login keeps the address it was saved with.
  - Only `https://` addresses are accepted.

## Roles and permissions

`vamana auth status --json` lists the caller's `permissions`.

| Permission | member | admin | owner |
|---|:-:|:-:|:-:|
| upload_videos, import_from_sources, manage_collections, run_ops, export_results, delete_own_content | ✓ | ✓ | ✓ |
| delete_any_content, manage_sources (connect/edit/delete buckets), manage_api_keys, manage_webhooks, manage_members, update_organization | | ✓ | ✓ |
| manage_owners, manage_billing, delete_organization | | | ✓ |

- **Anyone can view** the organization's content.
- **Deleting** a video, workspace or export needs `delete_any_content`, or
  being the one who created it.
- **403 `forbidden`** means the user's role lacks the permission. Tell the
  user which permission is needed; don't work around it.

## Connect a bucket

This needs `manage_sources` (an admin key). Any S3-compatible store works:
AWS S3, Google Cloud Storage (HMAC keys), Cloudflare R2, Backblaze B2, Tigris,
MinIO and others.

| Store | Endpoint | Region |
|---|---|---|
| AWS S3 | `https://s3.<region>.amazonaws.com` | e.g. `us-east-1` |
| GCS (HMAC) | `https://storage.googleapis.com` | `auto` |
| Cloudflare R2 | `https://<account-id>.r2.cloudflarestorage.com` | `auto` |
| Backblaze B2 | `https://s3.<region>.backblazeb2.com` | e.g. `us-east-005` |
| Tigris | `https://t3.storage.dev` | `auto` |

**What the keys must allow:**

- **Importing:** listing the bucket and reading its objects
  (`s3:ListBucket` and `s3:GetObject`).
- **Delivering exports to the bucket:** writing as well (`s3:PutObject`).

The connect step tests access before saving anything.

**Mode** (`--mode`):

- **`copy`** (the default): an approved import copies the files into Vamana's
  storage, so the customer's bucket can change later.
- **`link`**: files are read from the customer's bucket every time. Nothing
  is copied, so the bucket must keep them.

Non-interactive, with the keys in environment variables:

```sh
export VAMANA_SOURCE_ACCESS_KEY=... VAMANA_SOURCE_SECRET_KEY=...   # set by the user
vamana sources connect --name raw-footage --bucket my-bucket \
  --endpoint https://s3.us-east-1.amazonaws.com --region us-east-1 \
  --prefix recordings/ --mode copy --json
```

Or with a YAML file. It holds the **names** of the environment variables,
never the keys themselves:

```yaml
version: 1
name: raw-footage
bucket: my-bucket
endpoint: https://s3.us-east-1.amazonaws.com
region: us-east-1
prefix: recordings/        # optional: only this part of the bucket
credentials:
  access_key_env: FOOTAGE_ACCESS_KEY
  secret_key_env: FOOTAGE_SECRET_KEY
```

```sh
vamana sources connect --config bucket.yaml --json
```

The output has the source `id` and a few sample keys. Then check what's there:
`vamana sources browse SOURCE --prefix recordings/ --json`. One page comes
back at a time; pass the returned `next_cursor` as `--cursor` for the next.

Connecting starts nothing. Imports start only with `vamana imports start`.

## Change or remove a source

```sh
vamana sources edit SOURCE --name new-name --json
vamana sources edit SOURCE --mode link --json          # applies to imports started from now on
vamana sources edit SOURCE --region eu-west-1 --json   # checked against the bucket
VAMANA_SOURCE_SECRET_KEY=... vamana sources edit SOURCE --access-key AKIA... --json  # rotate keys
vamana sources delete SOURCE --json                    # refused while imported files still link to it
```

- **Endpoint, bucket and prefix can't change.** Connect a new source instead.
- **Wrong keys or region are rejected** and never saved.
