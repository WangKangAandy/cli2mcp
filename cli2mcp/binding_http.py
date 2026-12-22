"""Opt-in single-worker HTTP assembly, including the owner configuration page."""
import asyncio
import base64
from contextlib import asynccontextmanager
import hashlib
import hmac
from html import escape
from typing import Any
import json
from urllib.parse import parse_qs

from mcp.server.fastmcp import FastMCP
from starlette.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from .bindings import Bindings
from .server import build_server


class LiveMCP(FastMCP):
    def streamable_http_app(self):
        app=super().streamable_http_app()
        upstream=app.router.lifespan_context
        @asynccontextmanager
        async def lifespan(asgi):
            try:
                async with upstream(asgi) as state:yield state
            finally:self.bindings.close()
        app.router.lifespan_context=lifespan
        return app

    async def list_tools(self):
        tools=await super().list_tools()
        snapshot=[(self.bindings.data['active'][name]['repo'],endpoint)
                  for name,endpoint in self.bindings.live.items()]
        for repo,endpoint in snapshot:
            tools.extend(t.model_copy(update={'description':f'Registered from {repo}. {t.description}'})
                         for t in await endpoint.list_tools())
        return tools

    async def call_tool(self,name,arguments):
        endpoint=self.bindings.live.get(name)
        if endpoint is not None:
            lock=self.bindings.gates.setdefault(name,asyncio.Lock())
            async with lock:
                return await endpoint.call_tool(name,arguments)
        return await super().call_tool(name,arguments)

    async def list_resources(self):
        resources=await super().list_resources()
        for name,endpoint in self.bindings.live.items():
            root='cli2mcp://product/'+name
            resources.extend(r for r in await endpoint.list_resources() if str(r.uri)==root or str(r.uri).startswith(root+'/'))
        return resources

    async def read_resource(self,uri):
        endpoint=self.bindings.live.get(str(uri).removeprefix('cli2mcp://product/').split('/',1)[0])
        if endpoint and str(uri).startswith('cli2mcp://product/'):
            return await endpoint.read_resource(uri)
        return await super().read_resource(uri)


def page(store,notice=''):
    q=lambda s:escape(str(s),quote=True)
    def field(k,v):
        return f'<input type="hidden" name="{k}" value="{q(v)}">'
    def button(action,fields,label):
        return '<form method="post">'+field('action',action)+''.join(field(k,v) for k,v in fields.items())+f'<button>{q(label)}</button></form>'
    chunks=['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>CLI 绑定</title>',
            '<main><h1>CLI 绑定</h1><p>此页管理当前实例。所有连接此实例的客户端共用这些绑定。</p>',
            '<p>'+q(notice)+'</p>' if notice else '',
            '<h2>新增或更新</h2><form method="post">'+field('action','submit')+
            '<label>Tool 名称 <input name="name" required pattern="[a-z][a-z0-9_-]{0,62}"></label><br>'
            '<label>GitHub 仓库或发行物 URL <input type="url" name="source" required size="60"></label><br>'
            '<label>固定提交的 raw Skill URL <input type="url" name="skill" required size="60"></label><br>'
            '<button>创建配置请求</button></form><p>更新时填写相同 Tool 名。旧绑定在新版本验证成功前继续可用。</p>',
            '<h2>当前绑定</h2>']
    if not store.data['active']:chunks.append('<p>尚未绑定 CLI。</p>')
    for name,r in store.data['active'].items():
        if name in store.unavailable:
            chunks.append('<article><b>'+q(name)+'</b> · 已停用：'+q(store.unavailable[name])+
                          button('remove',{'name':name,'revision':store.revision(name)},'解除绑定')+'</article>')
            continue
        chunks.append(f'<article><b>{q(name)}</b> · {q(r["repo"])} · {q(r["probe_output"])}'
                      '<p>此处显示上次验证结果；业务登录状态未检测。</p><details><summary>版本与来源</summary><pre>'+
                      q(json.dumps(r,indent=2,ensure_ascii=False))+'</pre></details>'+
                      button('remove',{'name':name,'revision':r['revision']},'解除绑定')+'</article>')
    chunks.append('<h2>配置请求</h2>')
    for rid,r in reversed(store.data['requests'].items()):
        chunks.append('<article><b>'+q(r['name'])+'</b> · '+q(r['status'])+'<pre>'+q(json.dumps(r,indent=2,ensure_ascii=False))+'</pre>')
        if r['status']=='failed':
            chunks.append(button('submit',{k:r[k] for k in ('name','source','skill')},'用相同来源重新发起'))
        if r['status']=='pending':
            chunks.append('<p>回到 Agent 对话：请调用 manage_clis 查看请求 <code>'+rid+'</code>，再用 propose_cli_binding 提交方案。</p>')
        if r['status']=='proposed':
            if r['mode']=='existing':chunks.append('<p>复用：'+q(store.existing.get(r['repo'].lower()))+'</p>')
            chunks.append('<p>确认发行来源与校验值可信后再应用。服务端将运行 --version。</p>'+button('approve',{'rid':rid},'确认并在服务端验证'))
        chunks.append('</article>')
    return ''.join(chunks)+'</main></html>'


def build_binding_server(config,policy):
    store=Bindings(config,policy)
    server=build_server(config,server_class=LiveMCP,extra_instructions=
        f' Dynamic CLI names equal their tool names. If no suitable tool is registered, use manage_clis; the owner can configure bindings at {store.url}/bindings.')
    server.bindings=store

    @server.tool()
    async def manage_clis(request_id:str='')->dict[str,Any]:
        """Show the owner setup URL, active dynamic tools and server platform. Supply the request ID from the owner page for source URLs and available installation options."""
        return store.info(request_id)

    @server.tool()
    async def propose_cli_binding(request_id:str,mode:str,asset:str='',sha256:str='',reason:str='',references:list[str]|None=None)->dict[str,Any]:
        """Propose existing, release or manual. Inspect request and server OS/architecture first. For release use the versioned standalone binary and publisher SHA256. For manual explain the missing requirement. Optional references are explicit Markdown paths relative to the pinned Skill, e.g. references/commands.md. Only the owner page can apply a proposal."""
        return await store.propose(request_id,mode,asset,sha256,reason,references)

    @server.custom_route('/bindings',methods=['GET','POST'])
    async def owner(request):
        headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff',
                 'Content-Security-Policy':"default-src 'none'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"}
        auth=request.headers.get('authorization','')
        try:
            user,password=base64.b64decode(auth.removeprefix('Basic '),validate=True).split(b':',1)
            ok=auth.startswith('Basic ') and user==b'owner' and hmac.compare_digest(hashlib.sha256(password).hexdigest(),store.secret_hash)
        except ValueError:ok=False
        if not ok:return PlainTextResponse('Owner login required',401,headers={**headers,'WWW-Authenticate':'Basic realm="CLI2MCP owner", charset="UTF-8"'})
        if request.method=='GET':return HTMLResponse(page(store),headers=headers)
        if request.headers.get('origin')!=store.url:return PlainTextResponse('Origin mismatch',403,headers=headers)
        if request.headers.get('content-type','').split(';')[0]!='application/x-www-form-urlencoded':
            return PlainTextResponse('Expected form',415,headers=headers)
        try:
            buf=bytearray()
            async for chunk in request.stream():
                if len(buf)+len(chunk)>8192:return PlainTextResponse('Form too large',413,headers=headers)
                buf.extend(chunk)
            form=parse_qs(buf.decode(),strict_parsing=True,keep_blank_values=True,max_num_fields=8)
            f=lambda k:form[k][0]
            if f('action')=='submit':await store.submit(f('name'),f('source'),f('skill'))
            elif f('action')=='approve':await store.approve(f('rid'))
            elif f('action')=='remove':await store.unbind(f('name'),f('revision'))
            else:raise ValueError('Unknown action')
        except (ValueError,KeyError,OSError) as exc:return HTMLResponse(page(store,str(exc)),400,headers=headers)
        return RedirectResponse('/bindings',303,headers=headers)
    return server
