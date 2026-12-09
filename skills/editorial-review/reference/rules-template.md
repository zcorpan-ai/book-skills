+++
# Rules for the editorial-review skill (https://github.com/zcorpan-ai/book-skills).
# The front matter configures the scripts; the Markdown body is given to every reviewer,
# so keep secrets out of this file.

manuscript = "manuscript"          # directory with one Markdown file per chapter
order = "manuscript/Book.txt"      # reading order, one file name per line; or:
# files = ["preface.md", "intro.md"]   # (default: all *.md in name order)
exclude = []                       # files in the order that aren't chapters
slice-lines = 1200                 # lines per reviewer slice; longer chapters are split at headings
small-change-lines = 150           # changes smaller than this get one combined reviewer
model = "opus"                     # reviewer model
jobs = 8                           # reviewers at a time
build = "npm run build"            # optional; its warnings are part of the review
rendered = ["_site/book/index.html"]   # optional built HTML for check_rendered.py
style-guide = ["CLAUDE.md"]        # read at triage, never given to reviewers
pass-note = "This is the final editorial pass before the book is printed."

# Optional: sources the book quotes often; check_quotes.py compares block quotes with them.
# [[quote-sources]]
# name = "Some spec"
# url = "https://example.org/spec.html"
# path = "~/src/spec/source.html"   # local copy, preferred when present
# git-ref = "origin/main"           # read `path` at this ref

# Optional: names from code that should be in code spans; check_terms.py flags them elsewhere.
# [[code-terms]]
# name = "functions"
# words = ["fetch", "setTimeout"]
# followed-by = "calls?|functions?"   # optional regex the word must precede

# Optional: extra reviewer lenses (the prompt gets the book rules and output format around it).
# [[lenses]]
# name = "accessibility"
# prompt = "Your role: ... Read all files."
# change = true                     # also run for change reviews
+++

## The book

What it's about, who it's written by and in what voice (e.g., first person about the author's own work), and its stage.

Audience: who reads it and what they already know.

## Markup that isn't an error

- Every non-standard construct: shortcodes, custom fences and their notation, inline markup extensions, escapes, build-time replacements.
- Deliberate conventions a reviewer might flag: one paragraph per line, quotations kept verbatim, answers delayed on purpose, and so on.

## Technical reviewer expertise

The expertise needed, and what to check most closely (walkthroughs, examples against their output, version claims).

## First-time reader

The persona: background, what they know, how they read the book.

