import struct
def rd_u32(b,p): return struct.unpack_from('<I',b,p)[0],p+4
def rd_str(b,p):
    n,p=rd_u32(b,p); return b[p:p+n].decode('utf-8'),p+n
def parse_loctext(b):
    s,p=rd_str(b,0); assert p==len(b); return s
def build_loctext(s):
    e=s.encode('utf-8'); return struct.pack('<I',len(e))+e
def parse_subs(b):
    """-> list of (lang, [ [start,end,flag,text], ...])"""
    p=0; nl,p=rd_u32(b,p); out=[]
    for _ in range(nl):
        code,p=rd_str(b,p); bs,p=rd_u32(b,p); blk=b[p:p+bs]; p+=bs
        q=0; ns,q=rd_u32(blk,q); segs=[]
        for _ in range(ns):
            st,en,fl=struct.unpack_from('<ffI',blk,q); q+=12
            t,q=rd_str(blk,q); segs.append([st,en,fl,t])
        assert q==bs,(q,bs)
        out.append((code,segs))
    assert p==len(b)
    return out
def build_subs(langs):
    o=struct.pack('<I',len(langs))
    for code,segs in langs:
        blk=struct.pack('<I',len(segs))
        for st,en,fl,t in segs:
            e=t.encode('utf-8'); blk+=struct.pack('<ffII',st,en,fl,len(e))+e
        c=code.encode(); o+=struct.pack('<I',len(c))+c+struct.pack('<I',len(blk))+blk
    return o
def parse_readable(b):
    """codexreadableline: per lang: code, blocksize, then title str, 8 bytes?, body str"""
    p=0; nl,p=rd_u32(b,p); out=[]
    for _ in range(nl):
        code,p=rd_str(b,p); bs,p=rd_u32(b,p); blk=b[p:p+bs]; p+=bs
        out.append((code,blk))
    assert p==len(b)
    return out
def parse_readable_blk(blk):
    q=0; parts=[]
    while q<len(blk):
        s,q=rd_str(blk,q); parts.append(s)
    return parts
