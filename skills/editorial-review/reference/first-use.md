# First use: drafting the rules file

The rules file is `editorial-review.md` at the book repo's root. Start from `rules-template.md` in this directory.

1. Gather, without asking the user what you can read yourself:
   - the README, contributor docs and any style guide (CLAUDE.md, AGENTS.md, CONTRIBUTING.md, a `STYLE.md`);
   - the build setup (package.json scripts, Makefile, static site config), to find the manuscript directory, the reading order (a table of contents file, front matter, or file names), the build command and the rendered output (prefer a single-page build);
   - a skim of the manuscript: the first chapter in full, then a grep for non-standard syntax (shortcodes, custom fences, `|var|`-style inline markup, custom escapes, symbols in examples).
2. Fill in the front matter: manuscript, order or files, exclude (non-chapter pages), build, rendered, style-guide, model (`opus` unless the user says otherwise).
3. Write the body. Reviewers read it, and should judge style independently, so it contains only:
   - what the book is, who it's for, and its stage (draft, pre-print);
   - every piece of non-standard markup or deliberate convention that a reviewer would otherwise flag as an error;
   - the expertise the technical reviewer needs, and what to check most closely (walkthroughs, examples against their output);
   - the first-time reader's persona.

   Don't copy the style guide's preferences into it. Leave out anything secret: hidden puzzles, unpublished plans, private names. Those stay in the project's private instructions or your memory, and you check them at triage.
4. Optional, if the book quotes a few sources a lot (specs, standards, documentation): add `[[quote-sources]]` with a public `url` (and a local `path` if there's a checkout). If it discusses code by name: add `[[code-terms]]` lists. Run `check_terms.py` once and drop words that only produce noise.
5. Show the user the draft. Write it to the repo only when they approve; until then, pass it with `prepare.py --rules PATH` from a temp file.
6. After the first review, suggest committing the file, and tell the user how to make it the default for changes, e.g., a line in the project's agent instructions: "Before opening a PR or committing to the main branch, run the `editorial-review` skill on non-trivial manuscript changes; for trivial ones, review the diff yourself against the style guide."
