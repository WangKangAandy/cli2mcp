"""Synthetic CLI used only for controlled maintenance tests, not Agent results."""
import argparse
import json
from pathlib import Path


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--version-contract',type=int,choices=[1,2,3],required=True)
    opts,rest=p.parse_known_args()
    cli=argparse.ArgumentParser(prog='records')
    subs=cli.add_subparsers(dest='command',required=True)
    subs.add_parser('list')
    if opts.version_contract>=2:subs.add_parser('count')
    create=subs.add_parser('add' if opts.version_contract==3 else 'create')
    create.add_argument('--label' if opts.version_contract==3 else '--name',required=True)
    args=cli.parse_args(rest)
    path=Path('records.json')
    rows=json.loads(path.read_text()) if path.exists() else []
    if args.command in {'create','add'}:
        rows.append(getattr(args,'label',None) or args.name)
        path.write_text(json.dumps(rows),encoding='utf-8')
        print(json.dumps({'created':True}))
    elif args.command=='list':print(json.dumps(rows))
    else:print(json.dumps({'count':len(rows)}))


if __name__=='__main__':main()
