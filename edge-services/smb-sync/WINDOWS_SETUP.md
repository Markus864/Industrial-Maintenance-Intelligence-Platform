# SMB Document Sync — Windows Setup

## Install

```powershell
pip install watchdog smbprotocol httpx pywin32 python-dotenv structlog
```

## Dev/Test (local folder — no SMB share needed)

Create a test folder and drop some PDFs in:

```powershell
mkdir C:\TestDocs\Maintenance\Machine001\Electrical
mkdir C:\TestDocs\Maintenance\Machine001\Manuals
# Copy any PDF into one of these folders
```

Create `.env` in the `smb-sync` folder:

```
SMB_WATCH_PATH=C:\TestDocs\Maintenance
SMB_API_ENDPOINT=http://localhost:8000/api/v1/documents/upload
PLC_API_KEY=your-key
SMB_SYNC_INTERVAL_MINUTES=15
SMB_USE_POLLING=false
SMB_STATE_DB_PATH=smb_sync_state.db
```

Run:
```powershell
cd edge-services\smb-sync
python sync.py
```

Drop a PDF into the watch folder — you'll see:
```
10:15:03  INFO     Synced: C:\TestDocs\Maintenance\Machine001\Electrical\drawing.pdf
```

Modify the same PDF — it uploads again (hash changed).
Drop it again unmodified — nothing happens (hash unchanged).

## Production (real SMB share)

Mount the SMB share first using Windows credential manager, then point
`SMB_WATCH_PATH` at the mounted drive letter or UNC path.

For UNC paths directly (no mount):
- Set `SMB_USE_POLLING=true` — polling observer is more reliable over network drives
- Ensure the Windows service account has read access to the share

```
SMB_WATCH_PATH=\\intranet-server\documents\maintenance
SMB_USE_POLLING=true
```

## Document Type Auto-Detection

The sync service infers document type from the folder/filename:

| Keyword in path | Mapped type |
|---|---|
| `electrical`, `elec`, `schematic` | `electrical_drawing` |
| `mechanical`, `mech` | `mechanical_drawing` |
| `manual`, `instruction`, `procedure` | `manual` |
| `work_instruction`, `wi_`, `sop` | `work_instruction` |
| `safety`, `msds`, `sds`, `lockout`, `loto` | `safety_document` |
| (anything else) | `other` |

Organize your SMB share folders using these keywords for automatic classification.

## How It Works

1. **Startup** — full scan of all PDFs, uploads any not yet in the state DB
2. **Real-time** — watchdog detects new/modified files instantly
3. **Fallback** — full scan every 15 minutes catches anything watchdog missed
4. **Hash check** — SHA-256 of each file is stored; only uploads if content changed
5. **No duplicates** — re-dropping the same file does nothing

## Troubleshooting

| Problem | Fix |
|---|---|
| `Watch path does not exist` | Set `SMB_WATCH_PATH` to a real folder in `.env` |
| Upload fails (connection refused) | Backend not running — events are lost (no buffer for SMB sync; backend must be up) |
| Network drive not triggering events | Set `SMB_USE_POLLING=true` |
| Access denied on SMB share | Run service as domain account with share read permissions |
