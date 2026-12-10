# Page data schema

`scripts/build_page.py` reads one JSON file in this shape, checks it, and puts
it into `assets/template.html`. It refuses a file that misses a required field.

Every string is shown as plain text. No field takes HTML.

```jsonc
{
  "meta": {
    "date": "2026-12-10",          // required
    "scope": "all",                 // required: "all" or the repo, e.g. "Valorpix/contacto"
    "since": "2026-12-03"           // start of the People window
  },
  "decisions": [{                   // PRs that need Stefan
    "repo": "Valorpix/contacto",    // required
    "number": 632,                  // required
    "url": "https://github.com/...",// required, must start with https://github.com/
    "title": "",                    // required
    "reasons": ["database"],        // why it is a decision
    "what": "",                     // required, for someone new to the project
    "why": "",                      // required, same
    "found": "",                    // what the review found
    "question": "",                 // required, the one question
    "recommendation": ""            // required, with the reason
  }],
  "people": [{"repo": "", "author": "", "line": ""}],
  "yours": [{"repo": "", "number": 0, "url": "", "title": "", "findings": [""]}],
  "done": [{"repo": "", "number": 0, "url": "", "title": ""}],
  "waitingAuthors": [{"repo": "", "number": 0, "url": "", "title": "", "why": ""}],
  "waitingChecks": [{"repo": "", "number": 0, "url": "", "title": "", "why": ""}],
  "errors": ["Could not read QA-DNA/onebdo: ..."]
}
```

## Rules

- Missing lists count as empty. Empty sections are hidden, except Decisions,
  which says "Nothing needs you right now".
- With `scope: "all"`, every section is grouped by repo.
- `people`: one line per author per repo. Join that author's `people_line`
  values from the review agents and the PRs merged since `since`, in a few
  words. Do not list PR numbers there.
- `waitingAuthors.why`: one line on what the author must fix.
- `waitingChecks.why`: the merge blockers from `pilot.py merge`.
