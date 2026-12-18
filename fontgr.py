import math,sys
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import RecordingPen,DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.areaPen import AreaPen
import pathops
from fontTools.misc.psCharStrings import T2CharString
import unicodedata
# Builds Greek capitals for Hemi Head from its own Latin glyphs, on the user's copy of the font.
def greekify(src,dst):
    f=TTFont(src); gs=f.getGlyphSet(); cmap=f.getBestCmap()
    cff=f['CFF '].cff; top=cff.topDictIndex[0]; cs=top.CharStrings
    CAP=f['OS/2'].sCapHeight; SL=math.tan(math.radians(12))
    def rec(ch):
        p=DecomposingRecordingPen(gs); gs[cmap[ord(ch)]].draw(p); return p
    def width(ch): return gs[cmap[ord(ch)]].width
    def xform(p,m):
        out=RecordingPen(); p.replay(TransformPen(out,m)); return out
    # work in "upright" space: deslant x' = x - y*SL ; reslant at end
    DES=(1,0,-SL,1,0,0); RES=(1,0,SL,1,0,0)
    def up(ch): return xform(rec(ch),DES)
    def bounds(p):
        b=BoundsPen(None); p.replay(b); return b.bounds
    def area(p):
        a=AreaPen(); p.replay(a); return a.value
    def flipv(p):  # flip vertically around cap/2 (upright space)
        return xform(p,(1,0,0,-1,0,CAP))
    def scale(p,sx,sy,cx=0,cy=0): return xform(p,(sx,0,0,sy,cx-cx*sx,cy-cy*sy))
    def move(p,dx,dy): return xform(p,(1,0,0,1,dx,dy))
    def merge(*ps):
        import pathops
        acc=None
        for p in ps:
            path=pathops.Path(); p.replay(path.getPen()); path=pathops.simplify(path,fix_winding=True)
            acc=path if acc is None else pathops.op(acc,path,pathops.PathOp.UNION,fix_winding=True)
        out=RecordingPen(); acc.draw(out); return out
    # outer contour direction: sign of area of 'I'
    SIGN=-1 if area(up('I'))>0 else 1
    def rect(x0,y0,x1,y1):
        p=RecordingPen()
        pts=[(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
        if SIGN<0: pts=pts[::-1]
        p.moveTo(pts[0]); [p.lineTo(q) for q in pts[1:]]; p.closePath(); return p
    # stroke metrics from E (horizontal bar) and I (stem)
    bI=bounds(up('I')); STEM=bI[2]-bI[0]
    bH=bounds(up('H'))
    # bar thickness: measure '-' height
    bm=bounds(up('-')); BAR=bm[3]-bm[1]
    pass
    new={}
    def union(p):
        path=pathops.Path(); p.replay(path.getPen()); path=pathops.simplify(path,fix_winding=True,clockwise=False)
        out=RecordingPen(); path.draw(out); return out
    def put(name,p,adv):
        p=xform(union(p),RES); pen=T2CharStringPen(adv,None); p.replay(pen)
        new[name]=(pen.getCharString(private=top.Private,globalSubrs=cff.GlobalSubrs),adv)
    # Gamma: flipped L
    put('Gamma',flipv(up('L')),width('L'))
    # Lambda: flipped V
    put('Lambda',flipv(up('V')),width('V'))
    # Pi: flipped U
    put('Pi',flipv(up('U')),width('U'))
    # Delta: Lambda + bottom bar
    lb=bounds(flipv(up('V')))
    put('Delta',merge(flipv(up('V')),rect(lb[0],0,lb[2],BAR)),width('V'))
    # Theta: O + inner bar
    ob=bounds(up('O')); cy=CAP/2
    put('Theta',merge(up('O'),rect(ob[0]+STEM*0.5,cy-BAR/2,ob[2]-STEM*0.5,cy+BAR/2)),width('O'))
    # Xi: three bars, width like E
    eb=bounds(up('E')); x0,x1=eb[0],eb[2]
    put('Xi',merge(rect(x0,0,x1,BAR),rect(x0,CAP-BAR,x1,CAP),rect(x0+STEM*0.6,cy-BAR/2,x1-STEM*0.6,cy+BAR/2)),width('E'))
    # Sigma: top bar, bottom bar, chevron
    w=eb[2]-eb[0]; sx0=eb[0]; sx1=eb[2]
    ch=RecordingPen(); th=STEM*1.0
    mid=sx0+w*0.55
    pts=[(sx0,CAP-BAR),(sx0+th*1.15,CAP-BAR),(mid+th*0.5,cy),(sx0+th*1.15,BAR),(sx0,BAR),(mid-th*0.65,cy)]
    if SIGN<0: pts=pts[::-1]
    ch.moveTo(pts[0]); [ch.lineTo(q) for q in pts[1:]]; ch.closePath()
    put('Sigma',merge(rect(sx0,0,sx1,BAR),rect(sx0,CAP-BAR,sx1,CAP),ch),width('E'))
    # Phi: I stem + O squashed
    O2=scale(up('O'),1.12,0.66,(ob[0]+ob[2])/2,cy)
    mx=(ob[0]+ob[2])/2
    put('Phi',move(merge(O2,rect(mx-STEM*0.42,0,mx+STEM*0.42,CAP)),(ob[2]-ob[0])*0.06,0),int(width('O')*1.12))
    # Psi: U shortened at top + stem
    ub=bounds(up('U'))
    U2=scale(up('U'),1.0,0.62,0,CAP)
    mxu=(ub[0]+ub[2])/2
    put('Psi',merge(U2,rect(mxu-STEM*0.45,0,mxu+STEM*0.45,CAP)),width('U'))
    # Omega: flipped U shortened to bottom gap + feet
    P=flipv(up('U'))
    fw=STEM*1.3
    ext=STEM*0.75
    put('Omega',move(merge(P,rect(ub[0]-ext,0,ub[0]+STEM,BAR),rect(ub[2]-STEM,0,ub[2]+ext,BAR)),ext,0),width('U')+int(2*ext))
    # add glyphs
    order=f.getGlyphOrder(); hm=f['hmtx']
    for n,(c,adv) in new.items():
        gn='uni_gr_'+n
        order.append(gn); cs.charStrings[gn]=len(cs.charStringsIndex) if hasattr(cs,'charStringsIndex') and cs.charStringsIndex is not None else None
        if hasattr(cs,'charStringsIndex') and cs.charStringsIndex is not None:
            cs.charStringsIndex.append(c); cs.charStrings[gn]=len(cs.charStringsIndex)-1
        else: cs.charStrings[gn]=c
        top.charset.append(gn) if gn not in top.charset else None
        hm[gn]=(adv,0)
    f.setGlyphOrder(order)
    f['maxp'].numGlyphs=len(order)
    same={'Α':'A','Β':'B','Ε':'E','Ζ':'Z','Η':'H','Ι':'I','Κ':'K','Μ':'M','Ν':'N','Ο':'O','Ρ':'P','Τ':'T','Υ':'Y','Χ':'X'}
    built={'Γ':'Gamma','Δ':'Delta','Θ':'Theta','Λ':'Lambda','Ξ':'Xi','Π':'Pi','Σ':'Sigma','Φ':'Phi','Ψ':'Psi','Ω':'Omega'}
    def base_cap(c):
        d=unicodedata.normalize('NFD',c)[0].upper()
        if c=='ς': d='Σ'
        return d
    for cp in range(0x370,0x400):
        c=chr(cp)
        try: nm=unicodedata.name(c)
        except: continue
        if 'GREEK' not in nm or 'LETTER' not in nm: continue
        b=base_cap(c)
        if b in same: g=cmap[ord(same[b])]
        elif b in built: g='uni_gr_'+built[b]
        else: continue
        for t in f['cmap'].tables:
            if t.isUnicode(): t.cmap[cp]=g
    f.save(dst); return dst

