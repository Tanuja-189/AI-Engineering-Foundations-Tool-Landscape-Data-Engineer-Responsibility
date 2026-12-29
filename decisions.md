# Pick the Right Primitive

## 1. Mart model boilerplate — Command

A project-scoped Command such as `/scaffold-mart` is appropriate because the developer explicitly invokes a repeatable workflow to generate the standard `schema.yml` test block and documentation block.

- Why not Skill: automatic relevance-based loading is discretionary and does not guarantee that scaffolding is invoked when desired.
- Why not Hook: scaffolding is a generation task, not a lifecycle validation or enforcement rule.

## 2. Hardcoded warehouse credentials — Hook

A Hook is appropriate because credential validation must execute independently of the model's judgment or a developer remembering to run a check.

- Why not Skill: the agent may not load or follow it.
- Why not Command: a developer can forget to invoke it.
- Scope: project-wide. A local Git pre-commit hook provides immediate feedback; mandatory server-side enforcement is needed to cover all contributors and bypass attempts.

## 3. Naming conventions — Skill

A project-scoped Skill can teach the agent to use snake_case and the `stg_`, `dim_`, and `fct_` prefixes when creating or reviewing models. Its description should explicitly mention model creation, naming and review so that the agent can discover it when relevant.

- Why not Command: naming guidance should not require manual invocation for every task.
- Why not Hook: the requirement is to provide contextual knowledge rather than enforce a blocking validation rule.
- Limitation: a Skill is loaded based on relevance, not guaranteed in every session. If the requirement literally means unconditional context injection, put the conventions in the project's AGENT.md (or AGENTS.md, depending on the harness). Among the three permitted choices, Skill is the closest fit.

## Working implementation: credential detection Hook

The implementation uses a Git pre-commit hook so that it runs for ordinary Git commits, whether initiated by a person or an agent. Since the actual warehouse key pattern was not supplied, this demonstration uses a fictional pattern: `WH_KEY_` followed by at least 16 alphanumeric characters. Replace it with the organization's approved pattern before production use.

### Installation

From the root of a test Git repository, save the following script as `.git/hooks/pre-commit` (do not overwrite an existing hook without integrating its checks):

```sh
#!/bin/sh
pattern='WH_KEY_[A-Za-z0-9]{16,}'
git grep --cached -I -q -E "$pattern" -- .
status=$?
case "$status" in
  0) echo 'BLOCKED: warehouse credential pattern detected.' >&2; exit 1 ;;
  1) exit 0 ;;
  *) echo 'BLOCKED: credential scan failed.' >&2; exit 1 ;;
esac
```

Make it executable using Git Bash or a Unix shell:

```sh
chmod +x .git/hooks/pre-commit
```

The script scans staged repository content rather than unstaged working files. It permits a commit when no match exists, blocks when a match exists, and fails closed on scan errors. It does not print the credential itself.

### Demonstration

Run these commands in a disposable repository with the hook installed and Git identity configured:

```sh
printf 'select 1;\n' > model.sql
git add model.sql
git commit -m 'Safe model'
echo $?

printf '%s\n' 'WH_KEY_1234567890ABCDEF' > secret.txt
git add secret.txt
git commit -m 'Unsafe model'
echo $?
git log --oneline
```

Actual results from executing the hook in a temporary Git repository:

| Test | Result | Commit exit code |
| --- | --- | --- |
| Safe SQL model | Commit succeeded | 0 |
| Dummy credential | BLOCKED: warehouse credential pattern detected. | 1 |

The Git history contained only the safe commit. The unsafe file remained staged; remove it from the test repository with `git rm --cached secret.txt` and delete the dummy file.

### Production enforcement and limitations

Local Git hooks are not automatically distributed by cloning and can be bypassed with `git commit --no-verify`. Therefore this working demonstration alone does not meet the absolute repository-wide guarantee. Version the hook in a shared hooks directory, configure it for contributors, and enable mandatory server-side secret scanning/push protection or a server-side pre-receive hook that rejects matching content in all incoming commits. Restrict bypass permissions. The sample scanner skips binary files and only recognizes the illustrative pattern; production scanning must cover the actual credential formats and relevant content. Server-side controls were not configured or tested because no repository or hosting platform was provided.

## Conclusion

Use Commands for explicitly invoked repetitive workflows, Skills for reusable contextual guidance, and Hooks for deterministic lifecycle checks. Mandatory repository security rules require enforcement at a boundary contributors cannot bypass.
