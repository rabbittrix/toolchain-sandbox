# AI agents

Three standard-library scripts live in `ai-agents/`. They are the sandbox's stand-in for the automation a release team would point at CI.

## Triage

```bash
python ai-agents/triage_agent.py --log failure.log --format markdown
python ai-agents/triage_agent.py --self-test
```

`analyze_log` is a local classifier. It redacts `sk-...`, `ghp_...`, `github_pat_...`, `AKIA...`, and `Bearer` tokens, then labels the log as `lint`, `test`, `build`, `package`, `runtime`, or `unknown`. The result is a JSON object:

| Field | Meaning |
| --- | --- |
| `summary` | One sentence |
| `category` | One of the labels above |
| `confidence` | 0 to 1 |
| `root_cause` | The suspected reason |
| `suggested_fixes` | Concrete next steps |
| `signals` | Log lines that drove the label |
| `engine` | `heuristic`, `openai`, or `ollama` |

`--engine auto` uses OpenAI when `OPENAI_API_KEY` is set, Ollama when `OLLAMA_HOST` is set, and the heuristic otherwise. Optional model names: `OPENAI_MODEL` (default `gpt-4o-mini`) and `OLLAMA_MODEL` (default `llama3.2`). If the model call fails or returns something that is not the expected JSON, the script keeps the heuristic and says so.

`.github/workflows/ai-triage.yml` runs after a failed CI workflow, writes that Markdown, and comments on the pull request. When GitHub does not attach a pull request (typical for fork runs, and `workflow_run` only reads the workflow from the default branch), it comments on the commit instead.

## Release notes

```bash
python ai-agents/release_notes_generator.py --version v0.1.0 --output release_notes.md
python ai-agents/release_notes_generator.py --since v0.1.0
```

The script runs `git describe --tags --abbrev=0` and `git log <tag>..HEAD`. Subjects are bucketed with conventional-commit prefixes (`feat`, `fix`, `perf`, `docs`, `test`, `build`, `ci`, `chore`, `refactor`). `BREAKING CHANGE` in the body, or a `!` before the colon, is a breaking change. With no git history it still prints a heading instead of failing, so a packaged tree without `.git` can call it.

The release workflow passes `GITHUB_REF_NAME` as the version and, when `GITHUB_REPOSITORY` is set, adds a compare link.

## Test-case generator

```bash
python ai-agents/test_case_generator.py --src src/compiler --format markdown
python ai-agents/test_case_generator.py --format json
```

It reads the compiler sources and `src/common` (where the opcode names live) and the files under `tests/`. Each implemented opcode becomes a row marked covered when a test mentions that word. Extra rows (`write-const`, `comment-only`, `sum-wide-dest`) stay missing until a test contains that id or snippet. The output is a list to pull from, not a patch.

## What the agents will not do

They do not push commits, update golden files, or rerun CI. Triage suggests a cause; a person decides whether the golden image, the test, or the compiler is wrong.
