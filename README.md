# Vamana agent skills

An [Agent Skill](https://agentskills.io) that teaches coding agents to use
Vamana through its `vamana` CLI and Python SDK. It works with Claude Code,
Codex, Cursor, GitHub Copilot, Gemini CLI and any agent that reads
`SKILL.md` skills.

With it, an agent can:

- install the CLI, log in, and connect a storage bucket;
- import videos with the **agent planner**, or write and test a **manual
  plan**;
- upload local files and build workspaces;
- find ops and run them on demand or as batch jobs, then follow the runs and
  download results;
- export MCAP, LeRobot or raw datasets, optionally to the customer's bucket;
- set up and verify webhooks;
- answer questions about the account ("what ops can I run?", "why is my
  import stuck?") by calling the CLI;
- write Python code and apps against the SDK.

```
skills/vamana/
├── SKILL.md                       # what the agent reads when the skill activates
├── references/                    # loaded only when a task needs them
│   ├── setup.md                   # install, API keys, login, profiles, roles, connect a bucket
│   ├── imports.md                 # phases, agent and manual planners, plan format, episodes, re-sync, uploads
│   ├── ops-and-jobs.md            # find ops, parameters, on demand vs batch, follow runs, outputs
│   ├── exports-and-webhooks.md    # formats, delivery to a bucket, webhook events and signatures
│   ├── python-sdk.md              # the SDK, CLI-to-SDK mapping, app patterns, method reference
│   ├── cli-commands.md            # every command and its main flags
│   └── errors.md                  # exit codes and every API error code
├── scripts/verify_webhook.py      # checks a webhook signature (standard library only)
└── evals/                         # test tasks and trigger queries
```

## 1. Install the skill

### Any agent, with the `skills` installer (recommended)

```sh
npx skills add vamana-ai/vamana-agent-skills              # this project; asks which agents
npx skills add vamana-ai/vamana-agent-skills -g           # all your projects
npx skills add vamana-ai/vamana-agent-skills -a claude-code -a codex -a cursor
npx skills update                                          # later: pull the newest version
```

It needs Node.js 18+. It finds the agents you have installed and copies
`skills/vamana` to the right folder for each one.

### Claude Code

As a plugin:

```
/plugin marketplace add vamana-ai/vamana-agent-skills
/plugin install vamana@vamana-agent-skills
```

Or copy it by hand:

```sh
git clone https://github.com/vamana-ai/vamana-agent-skills.git /tmp/vamana-agent-skills
cp -R /tmp/vamana-agent-skills/skills/vamana ~/.claude/skills/        # every project
# or: cp -R /tmp/vamana-agent-skills/skills/vamana .claude/skills/    # this project only
```

Check it with `/skills`; `vamana` should be in the list.

### Codex, Cursor, GitHub Copilot, Gemini CLI, OpenCode and others

These read the shared `.agents/skills/` folder in a project:

```sh
mkdir -p .agents/skills && cp -R /tmp/vamana-agent-skills/skills/vamana .agents/skills/
```

To make it available in every project, copy it to the agent's global folder
instead:

| Agent | Global folder |
|---|---|
| Codex | `~/.agents/skills/` |
| Cursor | `~/.cursor/skills/` |
| GitHub Copilot (VS Code) | `~/.copilot/skills/` |
| Gemini CLI | `~/.gemini/skills/` |
| OpenCode | `~/.config/opencode/skills/` |

For any other agent, see the
[installer's table of paths](https://github.com/vercel-labs/skills/blob/main/docs/agents.md).
The folder must keep its name, `vamana`, because it has to match the skill's
`name`.

## 2. Install the Vamana CLI

The skill drives the `vamana` CLI, so the machine needs it too. The skill
can walk the agent through this, but it's quicker to do it once yourself.

```sh
# Python 3.12+ and uv (https://docs.astral.sh/uv/)
uv tool install --force 'git+https://github.com/vamana-ai/vamana-platform-sdk.git@dev'
vamana version
```

- **Access:** the SDK repository is internal to `vamana-ai`. If the install
  says `Repository not found`, ask to be added to the organization, or run
  `gh auth login`.
- **Without uv:** `pipx install 'git+https://github.com/vamana-ai/vamana-platform-sdk.git@dev'`.
- **For Python projects that use the SDK:**
  `uv add 'vamana @ git+https://github.com/vamana-ai/vamana-platform-sdk.git@dev'`.

## 3. Log in (dev platform, until production is live)

The CLI points at Vamana production by default, but production isn't live
for this CLI yet. For now, log in to the dev platform:

1. In the dev web app (https://platform-dev.vamana.ai), open **Developers → API
   keys → Create key**. Only owners and admins can create keys. Pick
   **Full** to let the agent change things, or **Read only** for questions
   only.
2. Save it, choosing one of these:

   ```sh
   vamana auth login --base-url https://platform-api-dev.vamana.ai      # paste the key at the hidden prompt
   # or keep it out of disk entirely (e.g. from your secret manager):
   export VAMANA_API_KEY=vmn_... VAMANA_BASE_URL=https://platform-api-dev.vamana.ai
   ```

3. Check it: `vamana auth status`. It should show the dev address.

The skill does this setup on its own when it finds the CLI pointed at
production, and tells you it switched to dev. Don't paste the key into the
agent's chat; the skill tells agents never to ask for it there.

## 4. Try it

Ask your agent, in plain words:

- "What ops can I run in Vamana?"
- "Import `s3://our-bucket/aloha/` into a folder called aloha and show me the
  plan before anything is copied."
- "My import from the ego-dataset bucket looks stuck. What's going on?"
- "Caption every video in the 'pick-place' workspace overnight as a batch,
  then export a LeRobot dataset."
- "Write a FastAPI endpoint that receives Vamana webhooks and verifies them."

The agent should load the `vamana` skill (most agents show this) and use
`vamana ... --json` commands.

## Maintaining the skill

- **Source of truth:** the skill describes CLI 0.4.0.dev0 from the SDK's
  `dev` branch and the platform's `/v1` API. When either changes, update
  `references/cli-commands.md` from `vamana <command> --help`, and anything
  else the change touches.
- **Validate:** `uvx --from skills-ref agentskills validate skills/vamana`.
  This checks the frontmatter, the name, and the description length (1,024
  characters at most).
- **Check the result quality:** `skills/vamana/evals/evals.json` holds
  realistic tasks with assertions. Run each one in a fresh agent session, with
  and without the skill, against a test organization, then grade the
  assertions. See
  [Evaluating skills](https://agentskills.io/skill-creation/evaluating-skills).
- **Check triggering:** `tools/run_trigger_eval.sh skills/vamana/evals/trigger_queries.json`
  runs each query through Claude Code 3 times and reports how often the skill
  was loaded. It needs the `claude` CLI and `jq`. Should-trigger queries need
  a rate above 0.5; should-not queries need one below.
- **Keep `SKILL.md` lean** (under 500 lines). Detail goes in `references/`,
  with a line in `SKILL.md` saying when to read it.
- **Learn from mistakes.** When an agent gets something wrong, add the fix to
  **Gotchas** in `SKILL.md`.
