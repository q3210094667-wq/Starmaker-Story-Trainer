# tools

| Script | Purpose |
|---|---|
| `build_assets.py` | Build `portraits.dat` (plugin resource) and `ui_assets.zip` (editor resource) from **your own** extracted artwork. Both outputs are git-ignored. |
| `gen_char_data.py` | Regenerate `src/live-plugin/Data.g.cs` from the Python character/translation tables. Single source of truth. |
| `check_data_sync.py` | CI guard: fails if `Data.g.cs` drifted from the Python tables. |
| `dump_chars.py` | Export the 45-character table to JSON for review. |
| `ci.ps1` | Local CI: syntax, `Data.g.cs` sync, and a check that no game files or binaries are tracked. |

Typical use:

```powershell
# 1. artwork (optional)
python tools\build_assets.py --assets "D:\my-art" --out data

# 2. after editing CHARACTERS in the Python source
python tools\gen_char_data.py
python tools\check_data_sync.py

# 3. inspect the character table
python tools\dump_chars.py --out chars.json
```

`build_assets.py` expects:

```
<assets>\
  portraits.json     {"ana": {"cn": "安娜", "en": "Anna", "img": "<base64 jpg>"}, ...}
  bg_day.jpg
  bg_night.jpg
  bg_tech.jpg
```

Backgrounds are re-encoded to JPEG q86 and capped at 1920 px on the long edge
(`--max-bg 0` keeps the originals). Portrait images are copied byte-for-byte into
the plugin resource and into `ui_assets.zip`.
