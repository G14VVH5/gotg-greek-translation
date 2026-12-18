import struct,re
def scan_arrays(d):
    """find contiguous runs of resource header records. returns list of (start,[(off,type,refsz,datasz,x,sysm,vidm)])"""
    runs=[];i=0;n=len(d)
    while i<n-28:
        hs,=struct.unpack_from('<I',d,i)
        t=d[i+4:i+8]
        if hs>=24 and hs<0x100000 and re.fullmatch(rb'[\x20-\x7e]{4}',t):
            ty,rs,ds,x,sm,vm=struct.unpack_from('<4sIIIii',d,i+4)
            if rs==hs-24:
                recs=[];j=i
                while j<n-28:
                    hs2,=struct.unpack_from('<I',d,j)
                    if not re.fullmatch(rb'[\x20-\x7e]{4}',d[j+4:j+8]): break
                    ty,rs,ds,x,sm,vm=struct.unpack_from('<4sIIIii',d,j+4)
                    if rs!=hs2-24: break
                    recs.append((j,ty.decode(),rs,ds,x,sm,vm)); j+=4+hs2
                if len(recs)>=1:
                    runs.append((i,recs)); i=j; continue
        i+=1
    return runs
