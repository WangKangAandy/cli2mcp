"""Create configuration for a new local owner-managed HTTP instance."""
import argparse
import hashlib
import json
from pathlib import Path
import secrets


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path,help='New directory; existing directories are never overwritten')
    p.add_argument('--port',type=int,default=8765)
    p.add_argument('--allow-release',action='append',default=[],metavar='OWNER/REPO')
    p.add_argument('--existing',action='append',default=[],metavar='OWNER/REPO=ABSOLUTE_PATH')
    a=p.parse_args()
    if not 0<a.port<65536:p.error('port must be between 1 and 65535')
    from .bindings import source_repo
    existing={}
    try:
        for spec in a.existing:
            repo,path=spec.split('=',1)
            source_repo('https://github.com/'+repo)
            if not Path(path).is_absolute() or not Path(path).is_file():raise ValueError('existing executable must be an absolute file path')
            existing[repo]=str(Path(path).resolve())
        for repo in a.allow_release:source_repo('https://github.com/'+repo)
    except ValueError as exc:p.error(str(exc))
    a.directory.mkdir(parents=True,exist_ok=False)
    token=secrets.token_urlsafe(32)
    config=a.directory/'server.json';policy=a.directory/'policy.json'
    config.write_text(json.dumps({'server':{'transport':'streamable-http','host':'127.0.0.1','port':a.port},'clis':[]},indent=2),encoding='utf8')
    policy.write_text(json.dumps({'public_url':f'http://127.0.0.1:{a.port}','state_dir':'state',
                                 'admin_sha256':hashlib.sha256(token.encode()).hexdigest(),
                                 'existing':existing,'release_repositories':a.allow_release},indent=2),encoding='utf8')
    print(f'Owner username: owner\nOne-time display of owner password: {token}\n'
          f'Start: python -m cli2mcp --config "{config}" --bindings-policy "{policy}"')


if __name__=='__main__':main()
