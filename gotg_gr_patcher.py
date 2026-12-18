# Marvel's Guardians of the Galaxy - Ελληνική μετάφραση (G14VVH5)
# Χτίζει τα αρχεία του παιχνιδιού τοπικά από τη μετάφραση. Δεν διανέμει αρχεία του παιχνιδιού.
import os,sys,re,json,glob,struct,time,shutil,zlib
HERE=os.path.dirname(os.path.abspath(sys.argv[0] if getattr(sys,'frozen',False) else __file__))
sys.path.insert(0,HERE)
from gotgfmt import *
from writer import patch_headerlib_group,idmap_chunks,load_index
PACK=os.path.join(HERE,'data')
def gen_font(b):
    """Adds Greek capitals to the user's own copy of the title font (built from its Latin glyphs)."""
    import tempfile,io
    from fontTools.ttLib import TTFont
    if 0x393 in TTFont(io.BytesIO(b)).getBestCmap(): return None   # already has Greek
    from fontgr import greekify
    d=tempfile.mkdtemp(); a=os.path.join(d,'in.otf'); o=os.path.join(d,'out.otf')
    open(a,'wb').write(b); greekify(a,o); r=open(o,'rb').read(); shutil.rmtree(d,ignore_errors=True); return r
def can_replace(path):
    """True if nobody holds the file in a way that blocks replacing it (game, antivirus, another patcher)."""
    try:
        import ctypes
        from ctypes import wintypes
        k=ctypes.WinDLL('kernel32',use_last_error=True)
        k.CreateFileW.restype=wintypes.HANDLE
        k.CreateFileW.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,wintypes.LPVOID,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
        h=k.CreateFileW(path,0x00010000,7,None,3,0x80,None)   # DELETE access: fails only if a handle forbids delete/rename
        if h in (None,wintypes.HANDLE(-1).value): return False
        k.CloseHandle(h); return True
    except Exception:
        return True
def release_handles(e):
    """Drop the traceback so open game files are closed while the window waits for Enter."""
    import gc
    try: e.__traceback__=None
    except Exception: pass
    sys.last_traceback=None; gc.collect()
def chunks_consistent(rt,idm,keys):
    """The libs we patch have exactly the size the idmap describes (24-byte header + resources)."""
    idx=load_index(rt); seen=set()
    for libkey,res in idmap_chunks(os.path.join(rt,idm)):
        if libkey not in keys: continue
        seen.add(libkey)
        if libkey not in idx: return False
        f=os.path.join(rt,idx[libkey])
        if not os.path.exists(f) or os.path.getsize(f)!=24+sum(sz for _,sz in res): return False
    return seen==keys
def write_map(rt,idm,chunks):
    out=['<?xml version="1.0" encoding="utf-8"?>','<IDMap>']
    for n,(libkey,lib,sizes,tg) in enumerate(chunks):
        out.append(f'<Chunk Name="gr{n}"><ResourceLib File="{libkey}"/>')
        out+= [f'<Resource ID="{tg.get(str(i),"_r%d"%i)}" Size="{sz}"/>' for i,sz in enumerate(sizes)]
        out.append('</Chunk>')
    out.append('</IDMap>')
    open(os.path.join(rt,idm),'w',encoding='utf-8').write('\n'.join(out))
def ensure_maps(rt):
    """Steam installs lack the debug maps (.pc_idmaptxt / _index4All.txt). Write ours, after checking that the game files are the expected version."""
    M=json.load(open(os.path.join(PACK,'maps.json'),encoding='utf-8'))
    ix=os.path.join(rt,'_index4All.txt')
    if not os.path.exists(ix):
        open(ix,'w',encoding='utf-8').write('\n'.join(f'{k}*{v}' for k,v in M['index'].items())+'\n')
    elif not all(k in load_index(rt) for k in M['index']):
        return 'index'
    redo=[]
    for idm,chunks in M['maps'].items():
        p=os.path.join(rt,idm)
        if os.path.exists(p) and chunks_consistent(rt,idm,{c[0] for c in chunks}): continue
        for libkey,lib,sizes,tg in chunks:
            f=os.path.join(rt,lib)
            if not os.path.exists(f) or os.path.getsize(f)!=24+sum(sizes): return lib
        redo.append(idm)
    for idm in redo: write_map(rt,idm,M['maps'][idm])
    return None
def is_game(p):
    if not p: return False
    r=os.path.join(p,'runtime')
    return os.path.isdir(r) and (os.path.exists(os.path.join(r,'_index4All.txt')) or bool(glob.glob(os.path.join(r,'*.pc_headerlib'))))
def normalize(p):
    """Accepts the game folder, a subfolder of it (runtime/retail) or a parent that contains it."""
    p=p.strip().strip('"').strip("'")
    if not p: return None
    p=os.path.normpath(p)
    if os.path.isfile(p): p=os.path.dirname(p)
    for c in (p,os.path.dirname(p),os.path.dirname(os.path.dirname(p))):
        if is_game(c): return c
    try:
        for c in glob.glob(os.path.join(p,'*'))+glob.glob(os.path.join(p,'*','*')):
            if is_game(c): return c
    except OSError: pass
    return None
def epic_locations():
    out=[]
    base=os.path.join(os.environ.get('ProgramData',r'C:\ProgramData'),'Epic','EpicGamesLauncher','Data','Manifests')
    for m in glob.glob(os.path.join(base,'*.item')):
        try:
            j=json.load(open(m,encoding='utf-8',errors='replace'))
            loc=j.get('InstallLocation','')
            if 'guardians' in (j.get('DisplayName','')+j.get('AppName','')+loc).lower() or 'gotg' in loc.lower(): out.append(loc)
        except Exception: pass
    try:
        dat=os.path.join(os.environ.get('ProgramData',r'C:\ProgramData'),'Epic','UnrealEngineLauncher','LauncherInstalled.dat')
        for e in json.load(open(dat,encoding='utf-8',errors='replace')).get('InstallationList',[]):
            loc=e.get('InstallLocation','')
            if 'guardians' in (e.get('AppName','')+loc).lower() or 'gotg' in loc.lower(): out.append(loc)
    except Exception: pass
    return out
def steam_locations():
    out=[]; roots=[]
    try:
        import winreg
        for hive,key,val in ((winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam','SteamPath'),(winreg.HKEY_LOCAL_MACHINE,r'SOFTWARE\WOW6432Node\Valve\Steam','InstallPath')):
            try:
                with winreg.OpenKey(hive,key) as k: roots.append(winreg.QueryValueEx(k,val)[0])
            except OSError: pass
    except ImportError: pass
    roots+=[r'C:\Program Files (x86)\Steam',r'C:\Program Files\Steam']
    libs=[]
    for r in roots:
        libs.append(r)
        try:
            txt=open(os.path.join(r,'steamapps','libraryfolders.vdf'),encoding='utf-8',errors='replace').read()
            libs+=[x.replace('\\\\','\\') for x in re.findall(r'"path"\s+"([^"]+)"',txt)]
        except OSError: pass
    for l in libs:
        out+=glob.glob(os.path.join(l,'steamapps','common','Marvel*Guardians*'))
    return out
def find_game():
    for a in sys.argv[1:]:
        g=normalize(a)
        if g: return g
    here=normalize(HERE)
    if here: return here
    for c in epic_locations()+steam_locations():
        if is_game(c): return c
    for drive in 'CDEFGHIJ':
        if not os.path.exists(drive+':\\'): continue
        pats=[drive+r':\*\MarvelGOTG',drive+r':\*\*\MarvelGOTG',drive+r':\*\*\*\MarvelGOTG',drive+r':\*\steamapps\common\Marvel*Guardians*',drive+r':\*\*\steamapps\common\Marvel*Guardians*']
        for pat in pats:
            for p in glob.glob(pat):
                if is_game(p): return p
    return None
def ask_folder():
    """Folder picker; falls back to typing/dragging the folder into the window."""
    try:
        import tkinter as tk
        from tkinter import filedialog
        root=tk.Tk(); root.withdraw(); root.attributes('-topmost',True)
        p=filedialog.askdirectory(title='Διάλεξε τον φάκελο του Marvel\'s Guardians of the Galaxy')
        root.destroy()
        return p
    except Exception:
        return input('Σύρε εδώ τον φάκελο του παιχνιδιού (ή γράψε τη διαδρομή του) και πάτα Enter: ')
def main():
    for st in (sys.stdout,sys.stderr):
        try: st.reconfigure(errors='replace')
        except Exception: pass
    print('Marvel\'s Guardians of the Galaxy — Ελληνική μετάφραση v1.0.1 (G14VVH5)\n')
    game=find_game()
    while not game:
        print('Δεν βρέθηκε αυτόματα το παιχνίδι. Άνοιξε παράθυρο για να διαλέξεις τον φάκελό του')
        print('(συνήθως ...\\Epic Games\\MarvelGOTG ή ...\\steamapps\\common\\Marvel\'s Guardians of the Galaxy).')
        p=ask_folder()
        if not p: print('Δεν επιλέχθηκε φάκελος.'); input('Enter για έξοδο...'); return
        game=normalize(p)
        if not game: print('Αυτός ο φάκελος δεν περιέχει το παιχνίδι. Δοκίμασε ξανά.\n')
    rt=os.path.join(game,'runtime'); print('Φάκελος παιχνιδιού:',game)
    bad=ensure_maps(rt)
    if bad:
        print('\nΗ έκδοση του παιχνιδιού δεν ταιριάζει με αυτή τη μετάφραση (διαφέρει το αρχείο',bad,').')
        print('Αν μόλις ενημερώθηκε το παιχνίδι ή το έχεις πειράξει, κάνε "Verify" στο Epic/Steam και ξανατρέξε.')
        print('Αν το πρόβλημα μένει, η μετάφραση χρειάζεται ενημέρωση για τη νέα έκδοση. Δεν άλλαξε τίποτα.')
        input('Enter για έξοδο...'); return
    T=json.load(open(os.path.join(PACK,'translation.json'),encoding='utf-8'))
    loc,sub,rd=T['loc'],T['sub'],T['readable']
    fonts={k:open(os.path.join(PACK,v),'rb').read() for k,v in T.get('fonts',{}).items()}
    cx=T.get('codex',{}); fontgen=set(T.get('fontgen',[]))
    idx=load_index(rt)
    t0=time.time(); want={}
    print('Ανάλυση αρχείων...',flush=True)
    occ_by_idm={}
    for p in glob.glob(os.path.join(rt,'*.pc_idmaptxt')):
        txt=open(p,encoding='utf-8-sig').read()
        if 'pc_localizedtext' not in txt and 'pc_timedsubtitles' not in txt and 'pc_codexreadableline' not in txt and not any(t in txt for t in ('pc_characterdata','pc_loredata','pc_objectdata','pc_enemydata','pc_tutorialdata','pc_visordata')) and not any(f in txt for f in fonts): continue
        for libkey,res in idmap_chunks(p):
            if not libkey: continue
            off=24
            for rid,sz in res:
                hit=None
                if rid.endswith('(en).pc_localizedtext') and rid[:-len('(en).pc_localizedtext')] in loc: hit='loc'
                elif rid.endswith('.pc_timedsubtitles') and rid in sub: hit='sub'
                elif rid.endswith('.pc_codexreadableline') and rid in rd: hit='rd'
                elif rid in fonts or rid in fontgen: hit='font'
                elif rid in cx: hit='cx'
                if hit: occ_by_idm.setdefault(os.path.basename(p),[]).append((rid,idx[libkey],off,sz,hit))
                off+=sz
    # already patched?
    for idm,L in occ_by_idm.items():
        for rid,lib,off,sz,hit in L:
            if hit=='loc':
                f=open(os.path.join(rt,lib),'rb'); f.seek(off); s=parse_loctext(f.read(sz)); f.close()
                if re.search(r'[\u0370-\u03ff]',s) and '--update' not in sys.argv:
                    a=input('\nΗ μετάφραση είναι ήδη εγκατεστημένη. Να ενημερωθεί με αυτή την έκδοση; (ν/ο): ').strip().lower()
                    if a not in ('ν','n','y','v','ναι','yes'): return
                break
        break
    # free space: the biggest lib we rewrite needs a full temporary copy
    libs={lib for L in occ_by_idm.values() for _,lib,_,_,_ in L}
    need=max(os.path.getsize(os.path.join(rt,l)) for l in libs)*1.05+200*2**20
    free=shutil.disk_usage(rt).free
    if free<need:
        print(f'\nΔεν υπάρχει αρκετός ελεύθερος χώρος στον δίσκο του παιχνιδιού: χρειάζονται περίπου {need/2**30:.1f} GB, υπάρχουν {free/2**30:.1f} GB.')
        print('Ελευθέρωσε χώρο και ξανατρέξε. Δεν άλλαξε τίποτα.'); input('Enter για έξοδο...'); return
    # game running? the engine keeps its libs open without write sharing
    locked=[l for l in libs if not can_replace(os.path.join(rt,l))]
    if locked:
        print('\nΚάποια αρχεία του παιχνιδιού είναι κλειδωμένα. Περιμένω έως 1 λεπτό...',flush=True)
        for _ in range(30):
            time.sleep(2); locked=[l for l in locked if not can_replace(os.path.join(rt,l))]
            if not locked: break
    if locked:
        print('\n'+', '.join(sorted(locked)[:5]))
        print('Τα αρχεία του παιχνιδιού είναι ακόμα κλειδωμένα. Κλείσε το παιχνίδι (και άλλα παράθυρα του patcher) και ξανατρέξε. Δεν άλλαξε τίποτα.')
        input('Enter για έξοδο...'); return
    for t in glob.glob(os.path.join(rt,'*.tmp')):
        try: os.remove(t)
        except OSError: pass
    n=0; total=len(occ_by_idm)
    for idm,L in occ_by_idm.items():
        n+=1; repl={}
        fh={}
        for rid,lib,off,sz,hit in L:
            if rid in repl: continue
            with open(os.path.join(rt,lib),'rb') as f:
                f.seek(off); b=f.read(sz)
            if hit=='loc': repl[rid]=build_loctext(loc[rid[:-len('(en).pc_localizedtext')]])
            elif hit=='sub':
                L2=parse_subs(b); en=dict(L2)['en']; el=sub[rid]
                if len(el)!=len(en): continue
                newen=[[a,e,fl,t] for (a,e,fl,_),t in zip(en,el)]
                repl[rid]=build_subs([(c,newen if c=='en' else s) for c,s in L2])
            elif hit=='rd':
                L2=parse_readable(b); blk=b''.join(struct.pack('<I',len(s.encode()))+s.encode() for s in rd[rid])
                o=struct.pack('<I',len(L2))
                for c,bb in L2:
                    cc=c.encode(); nb=blk if c=='en' else bb
                    o+=struct.pack('<I',len(cc))+cc+struct.pack('<I',len(nb))+nb
                repl[rid]=o
            elif hit=='font' and rid in fontgen:
                g=gen_font(b)
                if g: repl[rid]=g
            elif hit=='font': repl[rid]=fonts[rid]
            elif hit=='cx':
                L2=parse_readable(b); blk=b''.join(struct.pack('<I',len(s.encode()))+s.encode() for s in cx[rid])
                o=struct.pack('<I',len(L2))
                for c,bb in L2:
                    cc=c.encode(); nb=blk if c=='en' else bb
                    o+=struct.pack('<I',len(cc))+cc+struct.pack('<I',len(nb))+nb
                repl[rid]=o
        for f in fh.values(): f.close()
        fh={}
        print(f'[{n}/{total}] {idm}',flush=True)
        patch_headerlib_group(rt,idm,repl,rt,log=lambda m:None)
    # settings strings
    s=os.path.join(PACK,'str_en.loc')
    if os.path.exists(s):
        dsts=[os.path.join(game,d,'str_en.loc') for d in ('retail','bin') if os.path.exists(os.path.join(game,d,'str_en.loc'))]
        dsts=dsts or glob.glob(os.path.join(game,'*','str_en.loc'))
        for d in dsts: shutil.copyfile(s,d)
    print(f'\nΟλοκληρώθηκε σε {round(time.time()-t0)} δευτερόλεπτα. Ξεκίνα το παιχνίδι με γλώσσα κειμένου English.')
    print('Απεγκατάσταση / μετά από ενημέρωση: "Verify" στο Epic/Steam και ξανά τρέξιμο του patcher.')
    input('Enter για έξοδο...')
if __name__=='__main__' and sys.argv[1:2]==['--where']:
    print('epic',epic_locations()); print('steam',steam_locations()); print('found',find_game())
    try:
        import tkinter; from tkinter import filedialog; print('picker ok')
    except Exception as e: print('picker missing',e)
    sys.exit(0)
if __name__=='__main__' and len(sys.argv)>2 and sys.argv[1]=='--selftest-font':
    r=gen_font(open(sys.argv[2],'rb').read()); import io; from fontTools.ttLib import TTFont
    print('font ok', len([c for c in TTFont(io.BytesIO(r)).getBestCmap() if 0x370<=c<0x400])); sys.exit(0)
if __name__=='__main__':
    try: main()
    except PermissionError as e:
        release_handles(e)
        for t in glob.glob(os.path.join(find_game() or '.','runtime','*.tmp')):
            try: os.remove(t)
            except OSError: pass
        print('\nΔεν ήταν δυνατή η εγγραφή στα αρχεία του παιχνιδιού:',e)
        print('Κλείσε το παιχνίδι και τον launcher (Epic/Steam) αν κάνει ενημέρωση, και ξανατρέξε.')
        print('Αν η διαδικασία είχε ξεκινήσει, κάνε πρώτα "Verify" στο Epic/Steam.'); input('Enter για έξοδο...')
    except Exception as e:
        import traceback; traceback.print_exc(); release_handles(e)
        print('\nΣφάλμα. Κάνε "Verify" στο Epic/Steam και ξανατρέξε. Αν επαναληφθεί, στείλε το παραπάνω μήνυμα στον G14VVH5.')
        input('Enter για έξοδο...')
