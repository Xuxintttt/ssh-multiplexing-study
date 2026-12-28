"""Typeset paper.md to paper.pdf. The data analysis does not need these dependencies."""
import io
import os
import re
from pathlib import Path
from functools import lru_cache

import matplotlib as mpl
from matplotlib.mathtext import MathTextParser
from matplotlib.font_manager import FontProperties
from fontTools.ttLib import TTFont as OpenFont
from fontTools import subset
from fontTools.varLib.instancer import instantiateVariableFont
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics as metrics
from reportlab.pdfbase.ttfonts import TTFont

ROOT=Path(__file__).resolve().parents[1]
SOURCE=(ROOT/"paper.md").read_text(encoding="utf-8")
SERIF=Path(os.environ.get("CJK_FONT","C:/Windows/Fonts/NotoSerifSC-VF.ttf"))
mpl.rcParams.update({"mathtext.fontset":"stix","mathtext.default":"it","pdf.fonttype":42})
FONT_DIR=Path(mpl.get_data_path())/"fonts/ttf"
W,H=A4
L=58
WIDTH=W-2*L
parser=MathTextParser("path")
leading=20.6
size=11.7
math_size=14.3
pages=SOURCE.split("<!-- page -->")


def fonts():
    for tag,file in [("R","STIXGeneral.ttf"),("B","STIXGeneralBol.ttf")]:
        metrics.registerFont(TTFont(tag,str(FONT_DIR/file)))
    for tag,wt in [("CN",410),("CNB",630)]:
        font=OpenFont(SERIF)
        lib=subset.Subsetter()
        lib.populate(text=SOURCE+"的，。−–“”‘’（）《》、×")
        lib.subset(font)
        if "fvar" in font:
            instantiateVariableFont(font,{"wght":wt},inplace=True)
        buf=io.BytesIO()
        font.save(buf)
        buf.seek(0)
        metrics.registerFont(TTFont(tag,buf))


@lru_cache(None)
def maths(s,fs):
    return parser.parse("$"+s+"$",dpi=72,prop=FontProperties(size=fs))


registered={}
def formula(c,x,y,s,fs):
    m=maths(s,fs)
    for ft,pt,num,dx,dy in m.glyphs:
        name=ft.fname
        if name not in registered:
            tag="ST"+str(len(registered))
            metrics.registerFont(TTFont(tag,name))
            registered[name]=tag
        tag=registered[name]
        if num not in metrics.getFont(tag).face.charWidths:
            raise ValueError(("math character unavailable",num,tag,s))
        c.setFont(tag,float(pt))
        c.drawString(x+float(dx),y+float(dy),chr(num))
    for dx,dy,a,b in m.rects:
        c.rect(x+float(dx),y+float(dy),float(a),float(b),fill=1,stroke=0)


def parts(text,fs,bold=False):
    # A token is (data, font, size, width, link). Keep formulas and Latin words intact.
    seq=[]
    for part in re.split(r'(\[[^\]]+\]\(https://[^)]+\)|\*\*[^*]+\*\*|\$[^$]+\$)',text):
        if not part:continue
        url=None
        strong=bold
        if part.startswith('**'):
            strong=True
            part=part[2:-2]
        if part.startswith('$'):
            f=fs*1.075
            s=part[1:-1]
            seq.append((s,"math",f,float(maths(s,f).width),None))
            continue
        if part.startswith('[') and '](https://' in part:
            part,url=part[1:-1].split('](',1)
        for token in re.findall(r'[\x21-\x7e]+|.',part):
            latin=ord(token[0])<128 or token in "–×−"
            font=("B" if strong else "R") if latin else ("CNB" if strong else "CN")
            pt=fs*(1.06 if latin else 1)
            width=metrics.stringWidth(token,font,pt)
            for letter in token:
                if ord(letter) not in metrics.getFont(font).face.charWidths and letter!=' ':
                    raise ValueError(("unsupported text glyph",letter,ord(letter),font))
            seq.append((token,font,pt,width,url))
    return seq


def width(seq):
    return sum(t[3] for t in seq)


def lines(seq,maxw):
    line=[]
    closing='、。．，）》”’：；！？〕】'
    opening='（《“‘〔【'
    for token in seq:
        if token[3]>maxw:
            raise ValueError("long token "+token[0])
        if width(line)+token[3]>maxw and line:
            tail=[]
            if token[0] in closing or line[-1][0] in opening:
                tail.insert(0,line.pop())
                while line and line[-1][0] in opening:tail.insert(0,line.pop())
            while line and line[-1][0]==" ":line.pop()
            if line:yield line
            line=tail
        if token[0]!=" " or line:line.append(token)
    if line:yield line


def draw(c,x,y,seq,justify=0):
    if not c:return
    gaps=[i for i,t in enumerate(seq[:-1]) if t[1].startswith("CN") or t[0]==" "]
    spacing=min(1.5,(justify-width(seq))/len(gaps)) if justify and gaps else 0
    i=0
    while i<len(seq):
        s,font,pt,w,url=seq[i]
        prev=x
        if font=="math":
            formula(c,x,y,s,pt)
            x+=w+(spacing if i in gaps else 0)
            i+=1
            continue
        gap=spacing if i in gaps else 0
        chunk=[]
        while i<len(seq):
            s1,f1,p1,w1,u1=seq[i]
            if (f1,p1,u1)!=(font,pt,url):break
            g=spacing if i in gaps else 0
            if len(chunk) and (g!=gap or len(chunk[-1])!=1 and gap):break
            chunk.append(s1)
            x+=w1+g
            i+=1
        c.setFont(font,pt)
        c.drawString(prev,y,"".join(chunk),charSpace=gap)
        if url:
            c.linkURL(url,(prev,y-2,x,y+pt),relative=0,thickness=0)


def blocksplit(page):
    return [x.strip() for x in page.strip().split("\n\n") if x.strip()]


def layout(c,index,page,scale=1.0):
    y=H-58
    bl=blocksplit(page)
    ref=False
    fs=size*scale
    lh=leading*scale
    def rule(yy,stroke):
        if c:
            c.setLineWidth(stroke)
            c.line(L,yy,W-L,yy)
    for i,b in enumerate(bl):
        if index==0 and i<4:
            pt=[17.5,12.2,12,11.5][i]*scale
            q=parts(b.lstrip("# "),pt,i==0)
            assert width(q)<WIDTH
            draw(c,(W-width(q))/2,y-pt,q)
            y-=[30,32,21,34][i]*scale
        elif b.startswith("##"):
            h=b.startswith("## ")
            if "参考文献" in b:ref=True
            if i>0:y-=(4 if bl[i-1].startswith("## ") else (10 if h else 6))*scale
            q=parts(b.lstrip("# "),fs*(1.19 if h else 1.045),True)
            assert width(q)<WIDTH
            draw(c,L,y-fs*1.09,q)
            y-=(27 if h else 24)*scale
        elif b.startswith("$$"):
            s=" ".join(b.splitlines()[1:-1])
            pt=math_size*scale
            m=maths(s,pt)
            if m.width>WIDTH:
                pt=pt*(WIDTH-3)/m.width;m=maths(s,pt)
            assert m.width<=WIDTH and pt>10.0,(s,pt,m.width)
            if c:formula(c,(W-m.width)/2,y-4-m.height+m.depth,s,pt)
            y-=m.height+15*scale
        elif b.startswith("|"):
            rows=[[s.strip() for s in line.strip('|').split('|')] for line in b.splitlines()]
            rows.pop(1)
            n=len(rows[0])
            tf=10.7*scale
            entries=[[parts(cell,tf,i==0) for cell in row] for i,row in enumerate(rows)]
            widths=[max(width(row[j]) for row in entries) for j in range(n)]
            spare=WIDTH-sum(widths)
            if spare<6*n:
                raise ValueError(("table too wide",index,n,spare,widths))
            widths=[v+spare/n for v in widths]
            y-=4*scale
            rule(y,.8)
            for j,row in enumerate(entries):
                x=L
                for k,seq in enumerate(row):
                    coord=x+5 if k==0 or n==2 else x+widths[k]-width(seq)-5
                    draw(c,coord,y-15.1*scale,seq)
                    x+=widths[k]
                y-=22.8*scale
                if j==0:rule(y,.38)
            rule(y,.8)
            y-=12*scale
        else:
            style=10.35*scale if ref else fs
            seq=parts(b,style)
            chunks=list(lines(seq,WIDTH))
            for k,row in enumerate(chunks):
                if width(row)>WIDTH+0.25:raise ValueError((b,width(row)))
                draw(c,L,y-style,row,WIDTH if k+1<len(chunks) and not ref else 0)
                y-=16.8*scale if ref else lh
            y-=(3.7 if ref else 6.5)*scale
    return y


def main():
    fonts()
    assert len(pages)==8
    c=canvas.Canvas(str(ROOT/"paper.pdf"),pagesize=A4,pageCompression=1,invariant=1,lang="zh-CN")
    c.setTitle("SSH 复用中的跨流干扰与连接数选择")
    c.setAuthor("Xuxintttt")
    c.setSubject("基于 DuskRain、Claude Cage 与 Mihomo 的配对实验")
    for i,page in enumerate(pages):
        mark="page"+str(i+1)
        c.bookmarkPage(mark)
        c.addOutlineEntry(blocksplit(page)[0].strip("# "),mark)
        sc=1.0
        while layout(None,i,page,sc)<47 and sc>.93:
            sc-=.005
        bottom=layout(c,i,page,sc)
        if bottom<46:raise RuntimeError(f"Page {i+1} does not fit: {bottom:.1f}")
        print(i+1,round(sc,3),round(bottom,1))
        c.setFont("R",10.5)
        c.drawCentredString(W/2,30,str(i+1))
        c.showPage()
    c.save()


if __name__=="__main__":main()
