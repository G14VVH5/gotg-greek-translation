# Marvel's Guardians of the Galaxy — Greek Translation patcher (G14VVH5)

Source code of `GOTG_Greek_Patcher.exe`, the installer of the Greek translation mod on Nexus Mods
(https://www.nexusmods.com/marvelsguardiansofthegalaxy/mods/17?tab=description).

## What it does
The patcher rebuilds the game's own text resources on the user's machine:
- reads the game's `runtime\*.pc_resourcelib` / `*.pc_headerlib` files,
- replaces the English text resources (localized text, subtitles, codex entries) with the Greek text from `data/translation.json`,
- adds Greek capitals to the game's title font (built from its own Latin glyphs, `fontgr.py`) and replaces the Journal font with an OFL font that has Greek,
- copies the PC settings strings (`str_en.loc`).

It only writes inside the game folder. It has no network code and does not start other processes.
No game files are distributed: `data/maps.json` is an index of resource names and sizes, used for the Steam
version, which does not ship the debug map files that the Epic version has.

Uninstall: verify the game files in Epic / Steam.

## Files
| File | Purpose |
|---|---|
| `gotg_gr_patcher.py` | entry point: finds the game, checks free space / locked files / game version, patches |
| `writer.py` | rewrites a resource library and updates its header library |
| `hdr.py` | parses header library records |
| `gotgfmt.py` | text resource formats (localized text, subtitles, codex blocks) |
| `fontgr.py` | builds Greek capitals for the title font from its Latin glyphs |
| `data/` | translation, resource index, Greek Journal font, settings strings |
| `gotg_gr.spec` | PyInstaller build spec |

## Build (Windows, Python 3.14)
```
pip install -r requirements.txt
pyinstaller --noconfirm --clean gotg_gr.spec
xcopy /E /I data dist\GOTG_Greek_Patcher\data
```
The result is `dist\GOTG_Greek_Patcher\GOTG_Greek_Patcher.exe` (PyInstaller "onedir", not "onefile", `noarchive=True`).

Run without building: `python gotg_gr_patcher.py` (needs `fonttools` and `skia-pathops`).

## Licenses
The code is released under the MIT License (see `LICENSE`).
Fonts: Caveat (modified with Greek glyphs from Mynerve) and Mynerve, both SIL Open Font License 1.1 (`licenses/`).
Marvel's Guardians of the Galaxy © MARVEL. Unofficial fan translation, not affiliated with Marvel, Eidos-Montréal or Square Enix.
