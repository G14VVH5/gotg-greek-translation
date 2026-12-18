import re,struct,os,shutil,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from hdr import scan_arrays
def al16(x): return (x+15)//16*16
def safe_replace(a,b,tries=60):
    """os.replace with retries: antivirus/launchers often hold freshly written game files for a while."""
    import time
    for i in range(tries):
        try: os.replace(a,b); return
        except PermissionError:
            if i==tries-1: raise
            if i==2: print('   (περιμένω να ελευθερωθεί ένα αρχείο του παιχνιδιού — ίσως το σαρώνει το antivirus...)',flush=True)
            time.sleep(2)
def load_index(rt):
    idx={}
    for l in open(rt+'/_index4All.txt',encoding='utf-8-sig'):
        l=l.strip()
        if '*' in l: k,v=l.rsplit('*',1); idx[k]=v
    return idx
def idmap_chunks(path):
    txt=open(path,encoding='utf-8-sig').read(); out=[]
    for ch in re.finditer(r'<Chunk Name="([^"]*)"[^>]*>(.*?)</Chunk>',txt,re.S):
        body=ch.group(2); m=re.search(r'ResourceLib File="([^"]*)"',body)
        res=[(r.group(1),int(r.group(2))) for r in re.finditer(r'ID="([^"]*)" Size="(\d+)"',body)]
        out.append((m.group(1) if m else None,res))
    return out
def src_path(rt,name,backup):
    p=os.path.join(backup,name) if backup else None
    return p if p and os.path.exists(p) else os.path.join(rt,name)
def patch_headerlib_group(rt,idm_name,repl,outdir,log=print,backup=None):
    """repl: dict resource_id->new bytes. Rewrites every lib of this idmap that contains a replaced id, + the headerlib."""
    idx=load_index(rt)
    hname=idm_name.replace('.pc_idmaptxt','.pc_headerlib')
    H=bytearray(open(src_path(rt,hname,backup),'rb').read())
    runs=scan_arrays(bytes(H))
    changed=False
    IDM_UPDATES={}
    for libkey,res in idmap_chunks(rt+'/'+idm_name):
        if not libkey or not any(r in repl for r,_ in res): continue
        lib=idx[libkey]; sizes=[s for _,s in res]
        cand=[(s,r) for s,r in runs if [x[3] for x in r]==sizes]
        assert len(cand)>=1,('no run match',lib)
        # if several identical runs, pick the one preceded by a BILR summary with same total; must be unique
        tot=sum(sizes)
        assert len(cand)==1,('ambiguous',lib,len(cand))
        rstart,recs=cand[0]
        sl=[r2[0] for s2,r2 in runs if len(r2)==1 and r2[0][1]=='BILR' and (r2[0][3]|(r2[0][4]<<32))==tot and s2<rstart]
        assert sl,('no summary',lib)
        summ=max(sl,key=lambda x:x[0])
        src=open(src_path(rt,lib,backup),'rb'); hdr=src.read(24)
        mag,z,dsz,c,dv=struct.unpack('<4sIQII',hdr); assert mag==b'BILR' and dsz==tot
        tmp=outdir+'/'+lib+'.tmp'; o=open(tmp,'wb'); o.write(b'\0'*24)
        newsz=[];inc=0;n=0
        for (rid,sz),rec in zip(res,recs):
            b=src.read(sz)
            if len(b)!=sz: raise IOError('short read')
            if rid in repl:
                nb=repl[rid]; n+=1
                if al16(len(nb))>al16(sz): inc+=al16(len(nb))-al16(sz)
                b=nb
            o.write(b); newsz.append(len(b))
        assert src.read(1)==b''
        src.close()
        ntot=sum(newsz); nc=min(c+inc,0xFFFFFFFF)
        o.seek(0); o.write(struct.pack('<4sIQII',b'BILR',z,ntot,nc,dv)); o.close()
        # headerlib: per-record sizes
        for rec,ns in zip(recs,newsz): struct.pack_into('<I',H,rec[0]+12,ns)
        # summary record: datasize, sysmem
        so=summ[0]; assert struct.unpack_from('<Q',H,so+12)[0]==tot and struct.unpack_from('<I',H,so+20)[0]==c
        struct.pack_into('<Q',H,so+12,ntot); struct.pack_into('<I',H,so+20,nc)
        # chunk descriptor u64 (outside record arrays)
        hits=[m for m in range(0,rstart-8) if struct.unpack_from('<Q',H,m)[0]==tot and not (so<=m<so+28)]
        assert len(hits)==1,('descriptor hits',lib,hits)
        struct.pack_into('<Q',H,hits[0],ntot)
        safe_replace(tmp,outdir+'/'+lib); changed=True
        IDM_UPDATES[libkey]=newsz
        log(f'{lib}: {n} res, data {tot}->{ntot}, c {c}->{nc}')
    if changed:
        open(outdir+'/'+hname,'wb').write(H)
        ip=src_path(rt,idm_name,backup); raw=open(ip,'rb').read(); bom=raw.startswith(b'\xef\xbb\xbf')
        txt=raw.decode('utf-8-sig')
        def fixchunk(m):
            body=m.group(0); lm=re.search(r'ResourceLib File="([^"]*)"',body)
            if not lm or lm.group(1) not in IDM_UPDATES: return body
            it=iter(IDM_UPDATES[lm.group(1)])
            return re.sub(r'(ID="[^"]*" Size=")(\d+)(")',lambda r:r.group(1)+str(next(it))+r.group(3),body)
        txt=re.sub(r'<Chunk Name="[^"]*"[^>]*>.*?</Chunk>',fixchunk,txt,flags=re.S)
        open(outdir+'/'+idm_name,'wb').write((b'\xef\xbb\xbf' if bom else b'')+txt.encode('utf-8'))
    return changed
