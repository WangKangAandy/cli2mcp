"""Build the dated PDF, editable Word and Typst source (pypandoc_binary, typst)."""
from pathlib import Path
import re
import pypandoc
import typst
import yaml

def main():
    root=Path(__file__).resolve().parents[2]
    paper=root/'docs/paper/manuscript.md'
    out=root/'artifacts/submission-20261214';out.mkdir(exist_ok=True,parents=True)
    title=yaml.safe_load(paper.read_text(encoding='utf8').split('---',2)[1])['title']
    s=pypandoc.convert_file(str(paper),'typst',extra_args=['--wrap=none']).replace('\r','')
    widths=iter(['columns: (47%, 25%, 28%)','columns: (29%, 13%, 18%, 20%, 20%)','columns: (26%, 17%, 19%, 17%, 21%)'])
    s,n=re.subn(r'columns: \([^\n]+\)',lambda m:next(widths),s)
    if n!=3:raise ValueError('Expected three manuscript tables')
    # Keep the table title with its figure rather than strand it at the page foot.
    s,n=re.subn(r'(#strong\[Table [123]\..*?\n\s*#figure\(.*?\n  \))(?=\n\n)',r'#block(breakable: false)[\1]',s,flags=re.S)
    if n!=3:raise ValueError('Expected three numbered figures')
    style='''#set document(title: [TITLE], author: "Wang Kang")
#set page(paper: "a4", margin: (x: 25mm, y: 21mm), numbering: "1", header: align(right,text(size: 8pt, fill: luma(95))[CLI2MCP / Remote CLI study]))
#set text(size: 10.8pt, font: "Libertinus Serif")
#set par(justify: true, leading: .59em, spacing: .8em)
#set table(inset: 4pt, stroke: .35pt + luma(175))
#show table: set text(size: 9pt)
#show link: set text(fill: rgb("#214e77"))
#align(left,text(size: 21pt, weight: "bold")[TITLE])
#align(left,text(size: 12pt)[Wang Kang])
#v(5pt)
'''
    t=out/'paper.typ';t.write_text(style.replace('TITLE',title)+s,encoding='utf8')
    typst.compile(str(t),output=str(out/'paper.pdf'))
    pypandoc.convert_file(str(paper),'docx',outputfile=str(out/'paper.docx'))
if __name__=='__main__':main()
