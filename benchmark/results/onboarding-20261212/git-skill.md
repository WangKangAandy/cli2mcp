# Git

Native executable: git. Use `git -C <repository> <command> ...` to select a repository.
`status --porcelain` lists pending changes; `branch --show-current` shows the branch.
`switch -c <branch>` creates and switches; `tag -a <tag> -m <message>` creates an annotated tag.
`add <path>` stages a file; `rm <path>` removes and stages deletion; `commit -m <message>` records staged changes.
`log -1 --format=%s` returns the latest commit message. `show HEAD:<path>` reads committed content.
Paths are relative to the repository selected with -C. Do not invoke an editor or modify credentials.
