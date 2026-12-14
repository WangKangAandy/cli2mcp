# Remote CLI Usage

When a registered CLI is available as an MCP tool:

1. Do not run the CLI through a local shell.
2. Select the registered MCP tool for the CLI using the mapping in server instructions; tool aliases may differ from CLI names.
3. Remove the executable name from the native command.
4. Preserve argument order and pass each argument as one array element.
5. Inspect `stdout`, `stderr`, `exit_code`, and `timed_out`.
6. If `exit_code` is non-zero, use `stderr` and the product skill to decide what to do.
7. Do not add pipes, redirects, command substitution, or shell operators.

Example:

```text
Native CLI:
fakecli list

Remote MCP call:
Tool: fakecli
Arguments:
{"args":["list"]}
```
