# book-skills

Agent skills for writing technical books in Markdown, also packaged as a Claude Code plugin.

## `editorial-review`

An editorial review of a whole manuscript, or of a change to it (a branch or pull request). The agent:

- copies the manuscript in reading order and slices it;
- runs isolated reviewer agents that see only that copy, with no access to your instructions, memory, git history or the web. They're a copy editor and a technical reviewer per slice, plus a whole-book editor and a first-time reader (for a change: a consistency check and a reader, or one combined reviewer for small changes);
- runs deterministic checks: the book's build, broken links and unrendered Markdown in the built HTML, names from code outside code spans, and block quotes compared with their sources;
- triages the findings against your style guide, verifies technical claims, fixes what should be fixed in separate commits, and lists what only the author can decide.

It also works for other long-form Markdown prose, like a blog post or documentation: list the files in the rules file. Specs and code have their own review skills.

Each book opts in with an `editorial-review.md` rules file at its repo root: a few settings, and what reviewers need to know about the book and its markup. On first use the agent drafts it and asks before saving it. See [`reference/rules-template.md`](skills/editorial-review/reference/rules-template.md).

Requirements: Python 3.11+, git, and the [Claude Code](https://claude.com/claude-code) CLI for the isolated reviewers (`gh` for pull requests). A whole-book review of a ~5,000-line book runs about 16 reviewer agents.

## Install

From Claude Code:

```
/plugin marketplace add zcorpan-ai/book-skills
/plugin install book-skills@book-skills
```

Or clone it and symlink it into your skills directory:

```
git clone git@github.com:zcorpan-ai/book-skills ~/git/zcorpan-ai/book-skills
ln -s ~/git/zcorpan-ai/book-skills ~/.claude/skills/book-skills
```

Then run `python3 skills/editorial-review/scripts/run.py --doctor` to check that reviewers are isolated.

## Tests

```
python3 -m unittest discover -s skills/editorial-review/tests
```
