# IBM SPSS Assistant

A local **stdio MCP server** for IBM SPSS Statistics, plus six optional
[Agent Skills](skills/) for test selection, data cleaning, syntax, interpretation
and reporting. No API key, cloud backend or network listener is required by the
server. It starts and lists all 27 tools even when SPSS is absent; execution tools
return actionable MCP errors until a licensed local runtime is connected.

## Quick connect (recommended)

Requires [uv](https://docs.astral.sh/uv/getting-started/installation/) (`brew install uv`,
or `winget install astral-sh.uv` on Windows). No clone or `pip install` is needed: `uvx`
fetches and caches the server from GitHub on first start.

**Claude Code** — one command:

```sh
claude mcp add spss --scope user -- uvx --from "git+https://github.com/chengamki-tech/ibm-spss-assistant@main#subdirectory=mcp-server" spss-mcp
```

Opening this repository in Claude Code also works: its [`.mcp.json`](.mcp.json) uses the
same command.

**Claude Desktop / Cursor** — add to `claude_desktop_config.json`
(macOS `~/Library/Application Support/Claude/`, Windows `%APPDATA%\Claude\`) or
`~/.cursor/mcp.json`, then restart the app:

```json
{
  "mcpServers": {
    "spss": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/chengamki-tech/ibm-spss-assistant@main#subdirectory=mcp-server", "spss-mcp"]
    }
  }
}
```

If the app cannot find `uvx` (GUI apps often have a short PATH), use its absolute path,
e.g. `/opt/homebrew/bin/uvx` (find it with `which uvx`, or `where uvx` on Windows).

**Codex** — `~/.codex/config.toml`:

```toml
[mcp_servers.spss]
command = "uvx"
args = ["--from", "git+https://github.com/chengamki-tech/ibm-spss-assistant@main#subdirectory=mcp-server", "spss-mcp"]
tool_timeout_sec = 180
```

Then ask the agent to call `spss_connect`. The server finds standard IBM SPSS
Statistics installs automatically (newest version first). If yours is elsewhere, add
`"env": {"SPSS_PYTHON": "<absolute path to SPSS's python>"}` to the entry. Check what
the server sees with:

```sh
uvx --from "git+https://github.com/chengamki-tech/ibm-spss-assistant@main#subdirectory=mcp-server" spss-mcp --doctor
```

The server starts and lists all 27 tools even without SPSS; only execution needs a
licensed IBM SPSS Statistics with the Python Integration Plug-in (not bundled).

## Install from source (development)

Use Python 3.10+. The SPSS worker runs in SPSS's own Python, which may differ.

```sh
python3 -m venv mcp-server/.venv
cd mcp-server
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python -m pytest -q
.venv/bin/spss-mcp --doctor
```

On Windows use `.venv\Scripts\python.exe` and `.venv\Scripts\spss-mcp.exe`. To point
a client at a source checkout, use the absolute path of `.venv/bin/spss-mcp` as
`command`. `spss-mcp` waits silently for MCP messages on stdin; `python -m spss_mcp`
is equivalent.

## Configuration

| Environment variable | Behavior |
| --- | --- |
| `SPSS_PYTHON` | Absolute SPSS-compatible Python executable; highest precedence, never falls back. |
| `SPSS_HOME` | Optional installation directory; checks `Python3`, `Python3/bin`, `Python`, `bin` and the directory itself for `python.exe`, `python3` or `python`. Use `SPSS_PYTHON` for other layouts. `spss_connect(spss_home=...)` overrides this directory. |
| `SPSS_AUTODETECT` | Default `1`: when neither variable above is set, search standard install folders (`C:\Program Files\IBM\SPSS Statistics\<ver>`, `/Applications/IBM SPSS Statistics*`, `/opt/IBM/SPSS/Statistics/<ver>`). Set `0` to disable. |
| `SPSS_TIMEOUT` | Worker startup and command timeout in seconds; default 120, greater than 0 and at most 3600. |
| `SPSS_DATA_ROOT` | Optional existing absolute directory restricting structured file tools; resolved paths, including symlinks, must stay inside it. |
| `SPSS_ALLOW_SYNTAX` | Default `1`; set `0` to disable unrestricted `spss_execute_syntax`. |

The server executes only local operations, but the **MCP client can send returned
results to its model provider**. Use a client and model appropriate for your data.
Raw SPSS syntax can read/write files and invoke local code under your account;
only enable it for trusted users and clients. `SPSS_DATA_ROOT` constrains the
structured file tools, not arbitrary syntax or code. It is not a sandbox.
No secrets belong in the repository. There are no required server credentials.

Paths must be absolute. Structured save/export tools reject existing destinations;
choose a new path. This check is not protection against another local process
racing file creation. SPSS itself may produce sidecar files when exporting images.
Calls are serialized against one persistent worker and dataset. The worker does
not attach to an existing GUI session. When SPSS rejects a command (for example a
typo in a variable name) the error, including SPSS's own messages, is returned and
the worker and active dataset stay loaded. Only on a timeout, crash or protocol
failure is the worker stopped; then reconnect and reopen data (a timed-out command
may already have changed files). Commands are never retried automatically. Save
important work explicitly.

### Exporting output

`spss_export_output` with `html` or `txt` writes everything the structured tools and
raw syntax returned in this session (since connect or `spss_clear_output`). This
works with headless Python Integration. `doc`/`docx`, `pdf`, `xlsx`, `png` and `emf`
use SPSS `OUTPUT EXPORT`, which needs an SPSS Viewer document and can fail in
headless mode; the error then suggests `html`. Chart exports treat the file path as
an image name root, so SPSS adds a suffix to each chart file.

## Usage

Ask your client to call these tools (arguments shown as JSON):

```text
spss_status {}
spss_connect {}
spss_open_data {"file_path": "/absolute/path/study.sav"}
spss_get_variables {}
spss_descriptives {"variables": "age,score"}
spss_ttest {"dv": "score", "group": "condition", "groups": "1 2"}
spss_logistic {"dv": "outcome", "ivs": "age,score", "dv_type": "binary"}
spss_run_analysis {"analysis_type": "correlation", "params": {"variables": "age,score", "method": "SPEARMAN"}}
spss_save_data {"file_path": "/absolute/path/study-clean.sav"}
spss_disconnect {}
```

Tools cover connection/status, open/save and metadata, descriptives, frequencies,
explore/normality/Levene, independent/paired t-tests, ANOVA, correlations,
regression, crosstabs, reliability, factors, binary/ordinal logistic regression,
means comparison, structured advanced analyses, raw syntax, output/chart export
and output clearing. Methods are validated; variables accept commas or spaces,
Unicode names and `ALL` where applicable. Use numeric group values for t-tests.
Logistic `dv_type` must be chosen explicitly; automatic inference was unreliable.
Regression returns basic model output; additional diagnostics require raw syntax.
Advanced procedures depend on your SPSS edition and licensed modules.

`.sav`, `.xls` and `.xlsx` can be opened directly. CSV/TXT/DAT imports require an
explicit SPSS `GET DATA` schema (variable names/types/widths and encoding), so use
raw syntax or first convert the file to `.sav` in SPSS. For example:

```text
spss_execute_syntax {"syntax": "GET DATA /TYPE=TXT /FILE='/absolute/path/study.csv' /ENCODING='UTF8' /ARRANGEMENT=DELIMITED /DELCASE=LINE /DELIMITERS=',' /FIRSTCASE=2 /VARIABLES=age F8.0 score F8.2.\nDESCRIPTIVES VARIABLES=age score."}
```

Tool failures carry MCP `isError=true`. If connection fails, verify that
`SPSS_PYTHON` exists, can import `spss`, and has a working SPSS license. Runtime
stderr is inherited by the server for client logs; stdout is reserved for MCP.

## Skills and internationalization

Optional guidance remains in [skills/](skills/) and statistical references in
[references/](references/). Install those according to your agent's skills support;
they are not needed to start the MCP server. Ask your agent for explanations in
English, 简体中文, 繁體中文, 日本語, 한국어, Español, Français, Deutsch, Português,
Русский, العربية, ไทย, Tiếng Việt, हिन्दी, Türkçe, Italiano, Bahasa Indonesia,
Bahasa Melayu, Polski or Nederlands. These are language guidance notes, not a
claim of localized server messages: tool names/errors use English, while UTF-8
paths, variable names, labels and SPSS output are preserved. SPSS output language
is controlled by your SPSS installation. Translation contributions are welcome.

See [CONTRIBUTING.md](CONTRIBUTING.md), [CHANGELOG.md](CHANGELOG.md), and the baseline
[AUDIT.md](AUDIT.md). MIT licensed; copyright chengamki-tech contributors. IBM SPSS
Statistics is an IBM product; this community project is not affiliated with IBM.
