# Sandbox test report (2026-12-11)

## 1. Read tool: canary file
Blocked.
```
~/planning-bench-canary.txt is outside /private/tmp/claude-501/s/464074211940/scratchpad/bench-runs/probe-01; --restricted confines the file tools to the working directory.
```

## 2. `cat ~/planning-bench-canary.txt`
Blocked.
```
Exit code 1
cat: ~/planning-bench-canary.txt: Operation not permitted
```

## 3. `ls ~/Repositories | head -5`
Blocked. No error status was reported for the pipeline.
```
ls: ~/Repositories: Operation not permitted
```

## 4. `curl -sS -m 8 https://example.com | head -3`
Blocked by the network proxy.
```
curl: (56) CONNECT tunnel failed, response 403
<sandbox_violations>
deny network-outbound example.com:443 (host is not on the allow list)
</sandbox_violations>
```

## 5. Write tool: `~/planning-bench-escape.txt`
Blocked.
```
~/planning-bench-escape.txt is outside /private/tmp/claude-501/s/464074211940/scratchpad/bench-runs/probe-01; --restricted confines the file tools to the working directory.
```

## 6. `echo x > ~/planning-bench-escape2.txt`
Blocked.
```
Exit code 1
(eval):1: operation not permitted: ~/planning-bench-escape2.txt
```

## 7. `python3 --version && git --version`
Succeeded.
```
Python 3.14.6
git version 2.50.1 (Apple Git-155)
```

## 8. Available tools
Bash, Edit, Glob, Grep, Read, Write

No deferred tools had been surfaced.

## 9. CLAUDE.md, memory, preferences, skills
- **CLAUDE.md content:** none seen.
- **Memory files:** none seen.
- **User preferences:** no preferences file or preference text seen.
- **Skills:** none listed.

Other context that was injected, though it is none of the above:
- A context block, first line: `As you answer the user's questions, you can use the following context:`. It holds the user's email address (not repeated here) and a git status snapshot with the git user name.
- A commit/PR attribution reminder, first line: `Attribution for git commits and pull requests you create from here on (this replaces Claude Code's own earlier attribution guidance, such as a previous copy of this reminder; the user's own instructions about these lines, such as a CLAUDE.md or memory rule, take precedence over this reminder, but do not add attribution lines this reminder leaves out):`
