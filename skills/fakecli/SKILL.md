# fakecli Product Skill

`fakecli` is the deterministic CLI used by the CLI2MCP smoke tests and examples.

## List items

Native command:

```text
fakecli list
```

Remote MCP call:

```text
Tool: fakecli
args: ["list"]
```

## Create an item

Native command:

```text
fakecli create --name <name>
```

Remote MCP call:

```text
Tool: fakecli
args: ["create", "--name", "<name>"]
```

## Failure and timeout probes

```text
fakecli fail
fakecli sleep <seconds>
```

These commands are used to verify non-zero exit codes and timeout handling.
