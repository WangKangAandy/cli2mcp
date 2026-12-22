from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
import re
import math

import yaml


class ConfigError(ValueError):
    """Raised when the CLI2MCP configuration is invalid."""


_TOOL_NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def valid_resource_key(key):
    return (isinstance(key,str) and re.fullmatch(r'[A-Za-z0-9._/-]+',key) is not None
            and all(part not in {'','.','..'} for part in key.split('/')))


def _number(value, label, integer=False):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
        raise ConfigError(f'{label} must be a finite number')
    if integer and not isinstance(value,int):
        raise ConfigError(f'{label} must be an integer')
    return value


def _boolean(value,label):
    if not isinstance(value,bool):raise ConfigError(f'{label} must be a boolean')
    return value


def _string(value,label):
    if not isinstance(value,str) or not value or '\x00' in value:
        raise ConfigError(f'{label} must be a non-empty string without NUL')
    return value


def _known(mapping,allowed,label):
    unknown=set(mapping)-set(allowed)
    if unknown:raise ConfigError(f'{label}: unknown fields {sorted(map(str,unknown))}')


@dataclass(frozen=True)
class ServerConfig:
    name: str = "cli2mcp"
    version: str = "0.2.0"
    transport: str = "stdio"
    host: str = "127.0.0.1"
    port: int = 8000
    endpoint: str = "/mcp"
    stateless_http: bool = True


@dataclass(frozen=True)
class CLIConfig:
    name: str
    command: str
    tool_name: str
    prefix_args: tuple[str, ...] = ()
    cwd: Path | None = None
    env: dict[str, str] = field(default_factory=dict)
    timeout_seconds: float = 120.0
    max_output_bytes: int = 1_048_576
    max_concurrency: int = 1
    product_skill: Path | None = None
    skill_resources: dict[str, Path] = field(default_factory=dict)


@dataclass(frozen=True)
class AppConfig:
    server: ServerConfig
    clis: tuple[CLIConfig, ...]
    source_path: Path


def _as_mapping(value: Any, label: str) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ConfigError(f"{label} must be a mapping")
    return value


def _as_string_list(value: Any, label: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list) or not all(isinstance(item, str) and '\x00' not in item for item in value):
        raise ConfigError(f"{label} must be a list of strings")
    return tuple(value)


def load_config(path: str | Path) -> AppConfig:
    source_path = Path(path).expanduser().resolve()
    if not source_path.is_file():
        raise ConfigError(f"configuration file does not exist: {source_path}")
    try:
        raw = yaml.safe_load(source_path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"invalid YAML: {exc}") from exc
    root = _as_mapping(raw, "configuration")
    _known(root,{'schema_version','server','clis'},'configuration')

    schema_version = root.get("schema_version", 1)
    if type(schema_version) is not int or schema_version != 1:
        raise ConfigError(f"unsupported schema_version: {schema_version}")

    server_raw = _as_mapping(root.get("server"), "server")
    _known(server_raw,ServerConfig.__dataclass_fields__,'server')
    server = ServerConfig(
        name=_string(server_raw.get("name", "cli2mcp"),'server.name'),
        version=_string(server_raw.get("version", "0.2.0"),'server.version'),
        transport=_string(server_raw.get("transport", "stdio"),'server.transport'),
        host=_string(server_raw.get("host", "127.0.0.1"),'server.host'),
        port=_number(server_raw.get("port", 8000),'server.port',integer=True),
        endpoint=_string(server_raw.get("endpoint", "/mcp"),'server.endpoint'),
        stateless_http=_boolean(server_raw.get("stateless_http", True),'server.stateless_http'),
    )
    if server.transport not in {"stdio", "streamable-http"}:
        raise ConfigError("server.transport must be stdio or streamable-http")
    if server.port <= 0 or server.port > 65535:
        raise ConfigError("server.port must be between 1 and 65535")
    if not server.endpoint.startswith('/') or '?' in server.endpoint or '#' in server.endpoint:
        raise ConfigError('server.endpoint must be an absolute HTTP path without query/fragment')

    raw_clis = root.get("clis", [])
    if not isinstance(raw_clis, list):
        raise ConfigError("clis must be a list")

    clis: list[CLIConfig] = []
    names: set[str] = set()
    tool_names: set[str] = set()
    base_dir = source_path.parent
    for index, raw_cli in enumerate(raw_clis):
        item = _as_mapping(raw_cli, f"clis[{index}]")
        _known(item,{'name','command','tool_name','prefix_args','cwd','env','timeout_seconds','max_output_bytes','max_concurrency','skill'},f'clis[{index}]')
        name = item.get("name")
        command = item.get("command")
        if not isinstance(name, str) or not name:
            raise ConfigError(f"clis[{index}].name must be a non-empty string")
        if not _TOOL_NAME_RE.fullmatch(name):
            raise ConfigError(f'clis[{index}].name must be a URI-safe identifier of at most 64 characters')
        _string(command,f'clis[{index}].command')
        tool_name = item.get("tool_name", name)
        if not isinstance(tool_name, str) or not tool_name:
            raise ConfigError(f"clis[{index}].tool_name must be a non-empty string")
        if not _TOOL_NAME_RE.fullmatch(tool_name):
            raise ConfigError(f"clis[{index}].tool_name contains unsupported characters")
        if name in names:
            raise ConfigError(f"duplicate CLI name: {name}")
        if tool_name in tool_names:
            raise ConfigError(f"duplicate tool_name: {tool_name}")
        names.add(name)
        tool_names.add(tool_name)

        cwd_raw = item.get("cwd")
        cwd = None if cwd_raw is None else (base_dir / _string(cwd_raw,'cwd')).resolve()
        if cwd is not None and not cwd.is_dir():
            raise ConfigError(f"cwd does not exist or is not a directory: {cwd}")

        skill_raw = _as_mapping(item.get("skill"), f"clis[{index}].skill")
        _known(skill_raw,{'product','resources'},'skill')
        product_skill_raw = skill_raw.get("product")
        product_skill = None
        if product_skill_raw is not None:
            product_skill = (base_dir / str(product_skill_raw)).resolve()
            if not product_skill.is_file():
                raise ConfigError(f"Product Skill file does not exist: {product_skill}")
        else:
            raise ConfigError(f"clis[{index}] must define skill.product")

        resources = {}
        for key,value in _as_mapping(skill_raw.get('resources'),'skill.resources').items():
            if not valid_resource_key(key):
                raise ConfigError('skill.resources keys must be explicit relative URI paths')
            if not isinstance(value,str) or not value:
                raise ConfigError('skill.resources values must be local file paths')
            reference=(base_dir/value).resolve()
            if not reference.is_file():raise ConfigError(f'Skill reference does not exist: {reference}')
            resources[key]=reference

        env_raw = _as_mapping(item.get("env"), f"clis[{index}].env")
        if not all(isinstance(key, str) and isinstance(value, str) for key, value in env_raw.items()):
            raise ConfigError(f"clis[{index}].env must contain string keys and values")
        if any(not key or '=' in key or '\x00' in key or '\x00' in value for key,value in env_raw.items()):
            raise ConfigError(f'clis[{index}].env contains invalid environment strings')
        timeout_seconds = _number(item.get("timeout_seconds", 120.0),'timeout_seconds')
        max_output_bytes = _number(item.get("max_output_bytes", 1_048_576),'max_output_bytes',integer=True)
        max_concurrency = _number(item.get("max_concurrency", 1),'max_concurrency',integer=True)
        if timeout_seconds <= 0:
            raise ConfigError(f"clis[{index}].timeout_seconds must be positive")
        if max_output_bytes <= 0:
            raise ConfigError(f"clis[{index}].max_output_bytes must be positive")
        if max_concurrency < 1:
            raise ConfigError(f"clis[{index}].max_concurrency must be at least 1")

        clis.append(
            CLIConfig(
                name=name,
                command=command,
                tool_name=tool_name,
                prefix_args=_as_string_list(item.get("prefix_args"), f"clis[{index}].prefix_args"),
                cwd=cwd,
                env=dict(env_raw),
                timeout_seconds=timeout_seconds,
                max_output_bytes=max_output_bytes,
                max_concurrency=max_concurrency,
                product_skill=product_skill,
                skill_resources=resources,
            )
        )

    return AppConfig(server=server, clis=tuple(clis), source_path=source_path)
