# -*- mode: python -*-
# Build: pyinstaller --noconfirm --clean gotg_gr.spec   (then copy the data folder next to the exe, see BUILD.md)
import os
P=SPECPATH
a = Analysis([os.path.join(P,'gotg_gr_patcher.py')], pathex=[P], binaries=[], datas=[],
             hiddenimports=['gotgfmt','writer','hdr','fontgr','pathops','fontTools.ttLib.tables.otTables'], hookspath=[], runtime_hooks=[],
             excludes=['unittest','pydoc','sqlite3','multiprocessing','asyncio','setuptools','pip'],
             noarchive=True)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='GOTG_Greek_Patcher', debug=False, strip=False, upx=False, console=True)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='GOTG_Greek_Patcher')
