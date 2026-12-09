# Triage

Reviewers saw only the manuscript and the rules body; you also have the book's style guides (the rules file's `style-guide` paths), the project's instructions and your memory. Decide every finding:

- **keep**: fix it, possibly differently from the suggestion;
- **drop**: with a short reason category, e.g., `style` (deliberate per the style guide), `quote` (inside quoted material), `wrong` (the reviewer is mistaken), `dup` (already covered), `taste`;
- **author**: only the author can decide (history, intent, first-person claims, permissions). List these in the report instead of fixing them.

## Rules

- Read the style guides first and drop findings that go against them, however reasonable they sound.
- Block quotes are verbatim. Don't edit wording inside them. Do fix a quote that is out of date or misquoted against its source; mark a source's own error with the book's `[sic]` convention (or whatever its style guide says).
- Check the project's instructions and your memory for passages that must stay as they are (hidden puzzles, legal text, examples tied to other material). Never mention such secrets in commits, PRs or reports.
- Verify every technical claim before changing the text: read the primary source (spec, documentation, source code at a pinned revision), and test output claims (rendered trees, program output) with a real implementation where you can. A reviewer's confidence isn't evidence. If you can't verify it, it's `author` or `drop`, not a fix.
- Don't put new first-person claims, intent or history in the author's mouth. Rephrase within what the cited sources support.
- If there's a better fix than the suggestion (e.g., pointing to where a story is already told instead of trimming a duplicate), use it and say so in the report.
- Several lenses reporting the same passage (`+N` in the table) usually means it's real.
- Flags: `Q` and `C` findings are usually drops unless they're about the quote or code being wrong or stale; `?` means the quote wasn't found, so locate it by hand.
- Check hits:
  - `check_quotes.py`: `code:` hits are missing code formatting; `text:` hits can be stale quotes, or noise from a match on the wrong passage, an elision, a book-side capital, or definition terms joined on one line. Open the source before editing.
  - `check_terms.py`: `Q` lines are quotes; add backticks only if the source had code markup (check it). Titles, console messages and other quoted strings stay as they are.
  - `check_rendered.py`: missing fragment targets are real; pattern hits are candidates.
- A finding that needs a decision between several reasonable fixes, or that changes meaning, goes to the user before you edit.
