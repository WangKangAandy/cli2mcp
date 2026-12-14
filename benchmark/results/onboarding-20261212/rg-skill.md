# ripgrep

Native executable: rg. Syntax: `rg [options] <pattern> <path>`.
`--json` emits one JSON event per line, including match events with line_number, path, lines and submatches.
`--fixed-strings` treats the pattern literally; `--word-regexp` restricts to whole words; `--ignore-case` ignores case.
Exit 0 means matches found, exit 1 means no match, exit 2 means an error. A no-match result can be a valid answer.
Use file paths and patterns as separate arguments. No file mutation is necessary for search tasks.
