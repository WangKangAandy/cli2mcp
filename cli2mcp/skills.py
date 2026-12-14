from __future__ import annotations

from pathlib import Path
from dataclasses import dataclass
import hashlib

FRAMEWORK_URI = "cli2mcp://framework/remote-cli"

DEFAULT_FRAMEWORK_SKILL = """# Remote CLI Usage

When a registered CLI is available as an MCP tool:

1. Do not run the CLI through a local shell.
2. Select the registered MCP tool for the CLI using the mapping in server instructions; tool aliases may differ from CLI names.
3. Remove the executable name from the native command.
4. Preserve argument order and pass each argument as one array element.
5. Inspect stdout, stderr, and exit_code.
6. If exit_code is non-zero, use stderr and the product skill to decide what to do.
7. Do not add pipes, redirects, command substitution, or shell operators.
8. Referenced product documents are read-only MCP Resources when registered. Discover their URIs with resources/list rather than reading server-local paths.
"""


def read_skill(path: Path) -> str:
    return path.read_text(encoding="utf-8")


@dataclass(frozen=True)
class SkillDocument:
    uri: str
    name: str
    text: str
    sha256: str


def load_product_documents(cli):
    """Only explicitly registered files; never expose arbitrary path reads."""
    base=f'cli2mcp://product/{cli.name}'
    paths=[(base,f'{cli.name}-product-skill',cli.product_skill)] if cli.product_skill else []
    paths.extend((base+'/'+key,cli.name+'-'+key,path) for key,path in sorted(cli.skill_resources.items()))
    documents=[]
    for uri,name,path in paths:
        text=read_skill(path)
        documents.append(SkillDocument(uri,name,text,hashlib.sha256(text.encode('utf-8')).hexdigest()))
    return tuple(documents)
