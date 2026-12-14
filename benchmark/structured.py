"""Handwritten command schemas for the corpus action subset.

This baseline is intentionally not advertised as all CLI functionality. Native
help remains available in every arm. No task values or reference answers here.
"""
from cli2mcp.runner import ExecutionOutput


def register_structured(server,invoke):
    @server.tool(description='Show repository working-tree status.')
    async def git_status(repository:str)->ExecutionOutput:
        return await invoke('git',['-C',repository,'status','--porcelain'])

    @server.tool(description='Switch Git branch, optionally creating it.')
    async def git_switch(repository:str,branch:str,create:bool=False)->ExecutionOutput:
        return await invoke('git',['-C',repository,'switch',*(['-c'] if create else []),branch])

    @server.tool(description='Create an annotated Git tag on HEAD.')
    async def git_tag(repository:str,tag:str,message:str)->ExecutionOutput:
        return await invoke('git',['-C',repository,'tag','-a',tag,'-m',message])

    @server.tool(description='Stage existing files in a Git repository.')
    async def git_add(repository:str,paths:list[str])->ExecutionOutput:
        return await invoke('git',['-C',repository,'add','--',*paths])

    @server.tool(description='Remove files and stage their deletion in Git.')
    async def git_remove(repository:str,paths:list[str])->ExecutionOutput:
        return await invoke('git',['-C',repository,'rm','--',*paths])

    @server.tool(description='Commit currently staged changes without opening an editor.')
    async def git_commit(repository:str,message:str)->ExecutionOutput:
        return await invoke('git',['-C',repository,'commit','-m',message])

    @server.tool(description='Inspect the current commit message.')
    async def git_log(repository:str)->ExecutionOutput:
        return await invoke('git',['-C',repository,'log','-1','--format=%s'])

    @server.tool(description='Execute one SQL statement through the configured SQLite CLI.')
    async def sqlite_sql(database:str,sql:str)->ExecutionOutput:
        return await invoke('sqlite',[database,sql])

    @server.tool(description='Search a file and return ripgrep JSON events.')
    async def rg_search(pattern:str,path:str,literal:bool=False,whole_word:bool=False,ignore_case:bool=False)->ExecutionOutput:
        args=['--json']
        if literal:args+=['--fixed-strings']
        if whole_word:args+=['--word-regexp']
        if ignore_case:args+=['--ignore-case']
        return await invoke('rg',args+['--',pattern,path])

    @server.tool(description='Read native command help for a registered CLI or subcommand.')
    async def cli_help(cli:str,subcommands:list[str]=[])->ExecutionOutput:
        if cli not in {'git','sqlite','rg'}:raise ValueError('Unknown CLI')
        return await invoke(cli,[*subcommands,'--help'])
