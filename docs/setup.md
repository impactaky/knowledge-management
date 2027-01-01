# Installation and configuration

## Local environment

Supported baseline for a checkout: Linux and uv, with Python 3.12+ (uv can provide
it). Python dependencies live in
`foundation/tools/knowledge-ui/.venv`; `uv.lock` pins the tested environment.
Exact browser packages and integrity hashes are in `deno.json` and `deno.lock`;
`scripts/build_browser_assets.py` reads the lock and fetches them from npm. Deno is
needed only to change those versions and to run the browser script tests, which are
skipped without it. No machine-wide Python packages, npm install, or runtime CDN is used.
Place any additional service executables under ignored `.tools/` if not already
available. uv is a prerequisite, not installed by this checkout.

Run the README setup commands at the checkout root. First installation needs
package-registry access. Subsequent `uv run --locked` uses the local environment.
Browser assets must be built once; normal UI startup does not download them.
The build preserves third-party notices beside generated assets.

## Install the UI as a command

The `knowledge-ui` wheel contains the UI, Core and the browser assets. Its users need
uv, but no checkout, shell script or Deno. Build it from a checkout:

```bash
uv run --locked --project foundation/tools/knowledge-ui \
  python foundation/tools/knowledge-ui/scripts/build_browser_assets.py
uv build --wheel --out-dir dist foundation/tools/knowledge-ui
```

Users install the file, or its URL, and start the UI. The commands are the same in
PowerShell:

```bash
uv tool install --python 3.12 ./knowledge_ui-0.1.0-py3-none-any.whl
knowledge-ui
```

The first start asks for the folder containing `CATALOG.md` and saves it to
`runtime.env` in the user's settings folder (`knowledge-ui --help` shows the path).
Later starts open the browser directly, and reuse an instance already running on the
same port. Press Ctrl+C to stop. `scripts/smoke_installed.py` checks an installed
command against a synthetic store.

## Select a store

`FEDERATION_CATALOG` takes precedence over `KNOWLEDGE_CATALOG`. Core CLI,
checker and indexer also accept `--catalog`; that explicit argument wins.
No implicit Catalog exists. Missing selection raises an error before UI startup.
Skills do not supply a fixed Catalog path. For work in this repository, its
`AGENTS.md` selects the root `CATALOG.md` unless the user chooses another store;
configure the tools explicitly with that path. The sample Catalog remains a
separate selection for demonstrations and tests.
Set an absolute Catalog path when launching from an MCP client or another directory.
The UI resolves it once at startup, while reading package contents and entrances
from that Catalog during requests. Restart to change the selected Catalog.

A Catalog section is `## Packages` or `## パッケージ`, with entries like:

```markdown
- [rules](rules/tooling.md) — Read when editing measurement scripts.
- [articles](articles/) — Reviewed explanations.
```

Paths resolve against the Catalog directory, not the shell working directory.
File entrances select the containing directory as package scope; they are not
single-file access restrictions. Directory entrances need no INDEX. Names and
resolved roots must be unique. Nested roots use the most specific owner. Use a
trailing slash for a directory, including one not yet created. Local absolute
paths and `file:` URLs are accepted; other URL schemes are rejected. An explicit
external package is a deliberate read authorization, not an implicit store.
Symlink targets cannot escape the package or reopen excluded work directories.

Use [templates/store/](../templates/store/) as described in [Create your store](../README.md#create-your-store).

## Configuration reference

| Variable | Behavior |
|---|---|
| `FEDERATION_CATALOG`, `KNOWLEDGE_CATALOG` | Required Catalog selection, in that precedence order |
| `MEILI_URL` | Optional explicit Meilisearch destination; no default and no automatic launch |
| `MEILI_API_KEY` | Optional bearer key, used by Core, UI and indexer; keep outside Git |
| `KNOWLEDGE_MANAGE_MEILI` | `1` enables launcher checking/starting local Meilisearch; default off (`0`) |
| `MEILI_BIN` | Path or binary name for Meilisearch; default `meilisearch` |
| `MEILI_DB_PATH` | Database path for managed Meilisearch; default `<data_dir>/meili_data` |
| `MEILI_MASTER_KEY` | Optional Meilisearch server master key; distinct from client `MEILI_API_KEY` |
| `OLLAMA_EMBED_URL` | Optional embedding API URL **as reached by Meilisearch**; configures its `default` embedder during indexing |
| `OLLAMA_EMBED_MODEL` | Model name, default `bge-m3` when an embedding URL is set |
| `KNOWLEDGE_MANAGE_OLLAMA` | `1` enables launcher checking/starting local Ollama service (requires `OLLAMA_HOST` or `OLLAMA_EMBED_URL`); default off (`0`) |
| `OLLAMA_BIN` | Path or binary name for Ollama; default `ollama` |
| `OLLAMA_HOST` | Host:port for Ollama daemon; required when `KNOWLEDGE_MANAGE_OLLAMA=1` (or derived from `OLLAMA_EMBED_URL`); no implicit default |
| `OLLAMA_MODELS` | Optional model storage directory for Ollama |
| `KNOWLEDGE_WARMUP_EMBEDDING` | `1` enables embedding model preload via `/api/embed` with `keep_alive=-1`; default off (`0`) |
| `OLLAMA_WARMUP_URL` | Optional launcher warmup endpoint override if distinct from Meilisearch's `OLLAMA_EMBED_URL`; used only for warmup, not service management |
| `KNOWLEDGE_AUTO_INDEX` | `1` enables startup indexing and file watching; default off (`0`); requires `MEILI_URL` |
| `KNOWLEDGE_WATCH_INTERVAL` | Watch interval in seconds, default 60 |
| `KNOWLEDGE_ENABLE_LIVE_MARIMO` | `1` enables live notebook execution; default off (`0`); requires optional `notebook` extra |
| `KNOWLEDGE_MARIMO_HOST` | Host for live marimo instances; defaults to `UI_HOST` or `127.0.0.1` |
| `UI_HOST`, `UI_PORT` | Browser bind address/port, default `127.0.0.1:7776` |
| `KNOWLEDGE_REVIEW_NOTIFIER` | Optional absolute executable path implementing review `whoami`, `status`, `deliver`; unset uses paste fallback |
| `KNOWLEDGE_UI_BASIC_AUTH_FILE` | File with `user:pbkdf2-sha256$iterations$saltHex$digestHex`; required and validated before any non-loopback UI startup |
| `KNOWLEDGE_UI_BASE_URL` | Base URL used by the article URL helper |
| `UV_CACHE_DIR` | Set to checkout `.cache/uv` for a local cache |
| `KNOWLEDGE_DATA_DIR` | Runtime logs and live notebook state; default `${XDG_STATE_HOME:-$HOME/.local/state}/knowledge-management` |
| `TMPDIR` | Optional location for machine-local indexing lock files and temporary work |

Accepted boolean values for all feature flags are `1`/`0`, `true`/`false`, `yes`/`no`, and `on`/`off` (case-insensitive).

Source Markdown/Python are originals. Index entries, chunks, caches and generated
browser assets are disposable derived state. Refresh operates on `entries` and
`chunks` in the selected backend; use a dedicated service for this Catalog.
`indexer --index-prefix` is for isolated experiments; UI/Core read the unprefixed
indexes, so do not set it for the browser's normal destination.

## Runtime launcher and service management

The common runtime launcher (`foundation/tools/knowledge-ui/run.sh`) provides
readiness checking, optional local backend process management, embedding warmup,
and child cleanup on exit or termination signals:

```bash
# UI-only / offline launch:
bash foundation/tools/knowledge-ui/run.sh

# Launch with an explicit environment file:
bash foundation/tools/knowledge-ui/run.sh --env-file /home/you/.config/knowledge-management/runtime.env
```

`run.sh` loads `${XDG_CONFIG_HOME:-$HOME/.config}/knowledge-management/runtime.env`
when present; an explicit `--env-file` wins. It runs the same code as the installed
`knowledge-ui` command, without opening a browser. Values already
present in the process environment take precedence over file contents.
A template environment file is available at `.env.example`.

When `KNOWLEDGE_MANAGE_MEILI=1` or `KNOWLEDGE_MANAGE_OLLAMA=1` is set:
- If the configured endpoint is already healthy, it is reused.
- If not running, the configured binary is launched and checked for readiness.
- Managed services are strictly local IPv4 loopback (`127.0.0.1`) or `localhost`: remote targets and IPv6 addresses are rejected during startup configuration validation.
- Managed HTTP endpoints cannot contain authentication credentials, custom path components, or query/fragment components.
- `OLLAMA_HOST` has no implicit default: service management (`KNOWLEDGE_MANAGE_OLLAMA=1`) requires `OLLAMA_HOST` or `OLLAMA_EMBED_URL`; `OLLAMA_WARMUP_URL` alone is for warmup, not management.
- When the UI stops or receives SIGTERM/SIGINT, owned process groups started by the launcher are terminated (on Windows, the child process tree); reused external processes remain running.
- Logs from owned services are written to `<KNOWLEDGE_DATA_DIR>/meilisearch.log` and `<KNOWLEDGE_DATA_DIR>/ollama.log`.

For systemd deployment, use the template at `foundation/tools/knowledge-ui/knowledge-ui.service.example`.

## Delivery and agent exchange configuration

The `propose`, `order` and `agent-exchange` skills are portable. They read user
configuration from outside this checkout and never from a committed real config.

`order` selects the implementation agent from its own config. The config path is
an explicit `ORDER_CONFIG`, then
`${XDG_CONFIG_HOME:-$HOME/.config}/knowledge-management/order.toml`. The
selection priority is an explicit order-level `kind`/native-args override (which
needs no config), then a candidate requested by name, then the optional router
when `[route] enabled = true`, then the configured default. The router is an
optional capability that depends on capability-router
(https://github.com/impactaky/capability-router): it reports a config and
service, and `--route ROUTE_CONFIG SERVICE` maps them through `[route.services]`
and `[route.configs.<id>]` to a kind and ordered native args. A config without
`[route]`, or with `enabled = false`, never calls the router and keeps the
previous flow. The default is `[implementation]`, either inline `kind` and
ordered `args`, or a `name` reference to a `[implementations.<name>]` entry.
Each named entry uses a non-blank, whitespace-free TOML key as its name and
declares a non-empty `kind`, ordered string `args`, and an optional non-empty
`label` (defaulting to the name). Named entries are the user's configured
choices, not a provider's live available-model list; the resolver never queries
a provider or launches an agent. The skill's `scripts/resolve-config.py`
validates the whole file and prints a JSON snapshot, with `--list` for
deterministic discovery, `--implementation NAME` to select one candidate for a
single order, and `--route ROUTE_CONFIG SERVICE` to resolve a router pair (all
mutually exclusive). A registry-only config without a default still lists and
selects, while default resolution, a missing or invalid config, an unknown name
and an ambiguous default stop the order before any agent starts. There is no
built-in kind or model and no fallback to another candidate. The optional
`[context] project_rules` names an absolute path template, whose only
placeholder `{repo}` expands to the real-path basename of the target
repository, for per-project rules. The skill's `scripts/build-prompt.py` joins
the worker prefix, those rules and the order body into the first prompt and
saves it as `prompt.md` beside the order; a missing config or rules file is
skipped with a notice, while an invalid config or a failed save stops before
sending. See
[order config example](../skills/order/config.example.toml).

Agent Exchange separates two user files with different purposes:

- Launcher config: `agent-exchange.toml`, selected by `AGENT_EXCHANGE_CONFIG`,
  then `${XDG_CONFIG_HOME:-$HOME/.config}/knowledge-management/agent-exchange.toml`.
  It names the responding agent `kind` and ordered `args`. See
  [config example](../skills/agent-exchange/config.example.toml).
- Deployment env: `agent-exchange.env`, selected by
  `AGENT_EXCHANGE_ENV_FILE`, then
  `${XDG_CONFIG_HOME:-$HOME/.config}/knowledge-management/agent-exchange.env`.
  It holds the skill directory, Exchange Directory, Herdr executable and
  session name, and is read only by the systemd adapter at install time.

```bash
skills/agent-exchange/scripts/install-systemd.sh --dry-run
skills/agent-exchange/scripts/install-systemd.sh
systemctl --user daemon-reload
```

The generated units embed only the resolved absolute `EnvironmentFile=` path,
so the systemd user manager does not need `XDG_CONFIG_HOME`. Full values,
dependencies and boundaries are in the
[Agent Exchange deployment reference](../skills/agent-exchange/references/deployment.md).

## Core and MCP

Core is an importable source package and a small CLI. From the checkout root:

```bash
export PYTHONPATH="$PWD/foundation/integrations/federation-core"
uv run --locked --project foundation/tools/knowledge-ui python -m federation_core catalog
uv run --locked --project foundation/tools/knowledge-ui python -m federation_core search 'window mean' --shallow
uv run --locked --project foundation/tools/knowledge-ui python -m federation_core grep 'UNIT_REQUIRED'
uv run --locked --project foundation/tools/knowledge-ui python foundation/integrations/federation-mcp/server.py
```

The last command waits for MCP stdio messages. Configure your client's MCP server
with the following structure, substituting your own absolute checkout and Catalog
paths (replace the runtime.env path with your XDG_CONFIG_HOME location if set;
JSON does not expand shell variables). `--directory` makes script resolution independent of the client's cwd.
MCP and UI can share the same `runtime.env` file via uv's `--env-file`. MCP stays a pure
client of configured backends and does not acquire launch duties.
Do not send UI logs to the MCP process's stdout.

```json
{
  "mcpServers": {
    "knowledge-federation": {
      "command": "uv",
      "args": [
        "run", "--locked",
        "--directory", "/path/to/checkout",
        "--project", "foundation/tools/knowledge-ui",
        "--env-file", "/home/you/.config/knowledge-management/runtime.env",
        "python", "foundation/integrations/federation-mcp/server.py"
      ],
      "env": {
        "UV_CACHE_DIR": "/path/to/checkout/.cache/uv"
      }
    }
  }
}
```

Tools are `get_catalog()`, `federation_search(query, deep=true)`,
`federation_grep(query)` and `federation_read(path)`. Read accepts an absolute
server-side path and returns UTF-8 `path`/`content` within the same published
Package scope as grep, up to 2,000,000 bytes. Excluded work, symlink escapes,
non-files and binary content produce tool errors. Deep search without a backend
reports `unavailable` while
retaining live entries; shallow search reports `not_requested`. Backend failure
never silently invokes grep. A reachable backend with a failing embedder reports
`degraded` and tries lexical article search. These are different from successful
searches with no matches. The agent receives claims and locators, not body prose.

## Optional backend

A dedicated Meilisearch executable is required only for indexed article search.
The real-backend smoke was verified with Meilisearch **1.48.3**. Obtain a binary
for your OS/architecture from the upstream distribution and place it at
`.tools/meilisearch`; it is not vendored or installed machine-wide here.
Start it in a separate terminal from this checkout:

```bash
mkdir -p .data/meili .data/dumps .data/snapshots
.tools/meilisearch --no-analytics --env development --http-addr 127.0.0.1:17700 \
  --db-path "$PWD/.data/meili" --dump-dir "$PWD/.data/dumps" --snapshot-dir "$PWD/.data/snapshots"
```

Then, with the sample Catalog still selected:

```bash
export MEILI_URL=http://127.0.0.1:17700
uv run --locked --project foundation/tools/knowledge-ui python foundation/tools/knowledge-ui/indexer.py
bash foundation/tools/knowledge-ui/run.sh
```

This creates lexical indexes without an embedder. Deep search consequently reports
`degraded`, with lexical article candidates. For semantic search, separately
supply Ollama with its `/api/embed` API and download the chosen model. A local
example, with an upstream Ollama executable placed at `.tools/ollama`:

```bash
export OLLAMA_HOST=127.0.0.1:11435
export OLLAMA_MODELS="$PWD/.data/ollama"
.tools/ollama serve
# In a second terminal with the same OLLAMA_HOST and OLLAMA_MODELS:
.tools/ollama pull bge-m3
export OLLAMA_EMBED_URL=http://127.0.0.1:11435/api/embed
export OLLAMA_EMBED_MODEL=bge-m3
uv run --locked --project foundation/tools/knowledge-ui python foundation/tools/knowledge-ui/indexer.py
```

Model download needs network access, disk and adequate memory/compute. The model
and runtime have their own licenses. Ollama execution and semantic relevance were
not validated in this extraction; the semantic-success transport test uses a
synthetic HTTP responder. Embedding failures fail the indexing command clearly.
Omitting `OLLAMA_EMBED_URL` leaves existing embedder settings unchanged; use a new
dedicated database for the lexical-only example.

Automatic refresh is opt-in (`KNOWLEDGE_AUTO_INDEX=1`). Manual UI refresh returns
an acceptance status from `POST /api/reindex`; poll `GET /api/reindex` until
`succeeded` or `failed`. CLI refresh waits for tasks and exits nonzero on failure.
It reconciles deleted documents and checks for source changes during indexing.

For a real disposable service test with automatic cleanup:

```bash
uv run --locked --project foundation/tools/knowledge-ui python scripts/smoke_backend.py --binary "$PWD/.tools/meilisearch"
```

It chooses a temporary loopback port/database, indexes synthetic data, withdraws
an article, verifies deletion and stops the process before checking outage behavior.

## Optional executable articles and integrations

Markdown needs no notebook runtime. To author or export trusted marimo notebooks:

```bash
uv sync --locked --project foundation/tools/knowledge-ui --extra notebook
uv run --locked --project foundation/tools/knowledge-ui --extra notebook marimo edit /path/to/article.py
uv run --locked --project foundation/tools/knowledge-ui --extra notebook marimo export html --sandbox --no-include-code /path/to/article.py -o /path/to/__marimo__/article.html
```

The UI serves frozen HTML without executing Python. For the explicit live action,
install the locked notebook extra into the project environment and launch the UI
using the shared runtime launcher:

```bash
uv sync --locked --project foundation/tools/knowledge-ui --extra notebook
KNOWLEDGE_ENABLE_LIVE_MARIMO=1 bash foundation/tools/knowledge-ui/run.sh
```

Or declare `KNOWLEDGE_ENABLE_LIVE_MARIMO=1` within your `--env-file`.
`KNOWLEDGE_MARIMO_HOST`, `KNOWLEDGE_MARIMO_PORT_START`/`END` and
`KNOWLEDGE_MARIMO_IDLE_SECONDS` default to loopback (or `UI_HOST`), 7780–7879 and
3600. Notebook sandbox dependencies declared in PEP 723 are resolved by uv and may
require network access. Live execution is disabled by default. Serve only trusted
stores: this browser intentionally allows draft previews and explicit indexing. Loopback binding permits unauthenticated use. Non-loopback
binding requires `KNOWLEDGE_UI_BASIC_AUTH_FILE`; absent, unreadable or malformed
credentials fail startup. Create the file with `python auth.py <file> <user>`
from `foundation/tools/knowledge-ui/` (interactive password, mode 0600). All UI
requests, including static assets and APIs, then require Basic authentication.
Use a trusted encrypted transport for remote access. Frozen HTML is trusted
active content.

Hermes is optional. Deployment-specific orchestration and workflows remain
outside this repository. Hermes may consume either the generic MCP
adapter or the [native memory provider plugin](../foundation/integrations/hermes-federation/README.md).
Configure the provider under `memory.federation` in `~/.hermes/config.yaml`:

- `catalog_path`: Local path to `CATALOG.md` (supports environment variables and `~`); mutually exclusive with `mcp_command`.
- `mcp_command`: Optional stdio MCP command as an argv array for a host without local knowledge files.
- `meili_url`: Optional local-mode Meilisearch URL for semantic search (e.g. `http://127.0.0.1:7700`); falls back to `MEILI_URL` in the environment. Remote mode uses the server configuration.

For remote prompt injection and tools, configure an argv such as:

```yaml
memory:
  provider: federation
  federation:
    mcp_command: [ssh, knowledge.example.invalid, env, FEDERATION_CATALOG=/srv/example-store/CATALOG.md, /srv/knowledge-management/foundation/tools/knowledge-ui/.venv/bin/python, /srv/knowledge-management/foundation/integrations/federation-mcp/server.py]
```

Choose either local `catalog_path` or remote `mcp_command`; both together are an
error, and neither means unconfigured. Remote mode fetches `get_catalog` on every
system prompt build (session start and compression in Hermes), injects
`<federation-catalog>` with a remote source label, and forwards search, grep and
read. Local mode retains search and grep. Each remote call starts and closes a
stdio subprocess with a 30-second exchange timeout; the provider client uses only
the standard library, independently of the installed MCP package version.
Connection, timeout and MCP errors yield an unavailable Catalog block during
prompt construction and `{"error": ...}` for tools. Automatic recall/write hooks
remain no-op.

Register the shared workflows through Hermes' normal skills directory by placing
symlinks under `~/.hermes/skills/` to the workflow directories in this checkout's
`skills/`. See [skill setup](workflow.md#skill-setup) for layout requirements.
There is no undeclared Hermes Python dependency in Core or MCP.
