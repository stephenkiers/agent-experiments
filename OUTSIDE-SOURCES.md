# Outside sources: a list, not evidence

These are things other people have published that bear on the same question. They are kept here as
a reading list. **Nothing on this page is adopted as fact by this repository.** No figure from any
of them was measured here, and the "what it says" column is a summary written by research agents
in December 2026 from one reading of each page. Read the source before repeating anything.

The page titles were fetched from the links on 2026-12-14. Nothing else on this page was checked.

## Vendor showcases

| Source | Article | Link | What it is said to describe (unverified) |
|---|---|---|---|
| Anthropic | Building a C compiler with parallel Claudes | https://www.anthropic.com/engineering/building-c-compiler | Parallel agents build a C compiler from a written goal, with existing compiler test suites and GCC as a reference |
| Anthropic | Harness design for long-running apps | https://www.anthropic.com/engineering/harness-design-long-running-apps | A planner agent expands a prompt of a few sentences into a specification before the build |
| OpenAI | Harness engineering: leveraging Codex in an agent-first world | https://openai.com/index/harness-engineering/ | A product with no hand-written code; intent comes from engineers' prompts, design documents and rules enforced by linters and structural tests |
| OpenAI Developers | Run long horizon tasks with Codex | https://developers.openai.com/blog/run-long-horizon-tasks-with-codex | A long unattended run working from a specification file the author wrote |
| Cursor | Scaling long-running autonomous coding | https://cursor.com/blog/scaling-agents | Hundreds of agents build a browser from a one-line goal |
| Shopify | Making the internet faster: Shopify's 90-day Storefront Renderer rewrite in Rust (2026) | https://shopify.engineering/rust | A rewrite checked against the existing renderer's output by a large existing test suite and live comparison |

## Studies and measurements

| Source | Article | Link | What it is said to report (unverified) |
|---|---|---|---|
| arXiv 2502.13069 | Ambig-SWE: Interactive Agents to Overcome Underspecificity in Software Engineering | https://arxiv.org/abs/2502.13069 | How much of their fully specified result agents recover when task details are removed and they may ask |
| arXiv 2507.02564 | LLMREI: Automating Requirements Elicitation Interviews with LLMs | https://arxiv.org/abs/2507.02564 | The share of known requirements a model-run interview recovers |
| arXiv 2404.10100 | LLM-Based Test-Driven Interactive Code Generation: User Study and Empirical Evaluation | https://arxiv.org/abs/2404.10100 | Whether showing people proposed tests to accept or reject helps them judge generated code |
| arXiv 2411.07091 | Impact of LLM-based Review Comment Generation in Practice: A Mixed Open-/Closed-source User Study | https://arxiv.org/abs/2411.07091 | How often developers accepted model-written review comments at two organisations |
| METR | Many SWE-bench-Passing PRs Would Not Be Merged into Main | https://metr.org/notes/2026-03-10-many-swe-bench-passing-prs-would-not-be-merged-into-main/ | How many agent patches that pass a benchmark's tests maintainers would merge |

## How to use this list

- An article may cite one of these as "X reports…", with the link, after the author has read it.
- A claim of the form "nobody has measured this" is not supported by this list. It only records
  what one search found.
