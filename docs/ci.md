# CI: open questions

- Should a change review run as a pull request check? Reviewers need a model API key in CI, and the triage step needs judgment: post the `locate.py` table as a comment instead of fixing?
- Which deterministic checks could gate a PR on their own (`check_rendered.py` missing targets, `check_quotes.py` `code:` hits) without a model?
- How to keep the cost bounded: only on PRs that touch the manuscript, and only the combined reviewer for small changes?
