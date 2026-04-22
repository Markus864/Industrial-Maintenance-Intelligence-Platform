## Windows 11 — python-snap7 Setup

### 1. Install the Python package

```powershell
pip install python-snap7 httpx python-dotenv
```

### 2. Get snap7.dll (Windows native library)

The easiest method — use the DLL bundled with python-snap7's extras:

```powershell
# This downloads the correct snap7.dll for your Python architecture (64-bit)
python -c "import snap7.loader; snap7.loader.load()"
```

If that errors, download manually:

1. Go to: https://github.com/gijzelaerr/python-snap7/releases
2. Download `snap7-full-x.x.x-win.zip` (match your python-snap7 version: `pip show python-snap7`)
3. Extract — copy `snap7.dll` (x86_64) to one of:
   - The directory where you run your scripts (`edge-services/plc-poller/`)
   - `C:\Windows\System32\`  ← easiest, works everywhere

Confirm it's found:
```powershell
python -c "import snap7; print('snap7 OK')"
```

---

### 3. Update machines.json

```json
{
  "asset_id": "PLC-001",
  "ip": "192.168.1.100",
  "rack": 0,
  "slot": 2
}
```

---

### 4. Test connection

```powershell
cd edge-services\plc-poller
python test_connection.py --ip 192.168.1.100 --scan-dbs
```

Expected output:
```
Connecting to PLC at 192.168.1.100 (rack=0, slot=2)...
  Connected!

CPU Info:
  Module type name : 6ES7 318-3EL00-0AB0
  AS name          : ...
  Module name      : CPU 319-3 PN/DP
  
CPU State:
  State: RUN
```

---

### 5. TIA Portal — Create DB1 (fault simulation)

1. Open your S7-319 project in TIA Portal
2. **Program blocks → Add new block → Data Block → DB1**
   - Name: `DB_Faults`
   - Type: Global DB
3. Add these 8 BOOL variables:

| Name | Type | Initial Value |
|---|---|---|
| Fault_EStop | Bool | False |
| Fault_OverTemp | Bool | False |
| Fault_Pressure | Bool | False |
| Fault_ConveyorJam | Bool | False |
| Fault_Drive | Bool | False |
| Fault_SensorLoss | Bool | False |
| Fault_CommsTimeout | Bool | False |
| Fault_PowerCycle | Bool | False |

4. **Compile → Download to PLC**
5. Open **Watch and Force Table** → add `DB1.Fault_EStop`
6. Set value to `TRUE` and **Modify** — the poller will detect it

---

### 6. Run the poller

```powershell
python test_connection.py --ip 192.168.1.100 --read-db 1
python poller.py
```

Then in TIA Portal Watch Table, toggle `DB1.Fault_EStop = TRUE`.  
You'll see in the terminal:
```
10:32:15  INFO     FAULT DETECTED: PLC-001 / E_STOP
```

For manual start/stop against the live demo API, use the included helper scripts from this folder:

```powershell
.\start-poller.ps1
.\status-poller.ps1
.\stop-poller.ps1
```

These scripts use the local `.env` in `edge-services/plc-poller/`, write the PID to `poller.pid`, and write logs to `poller.out.log` / `poller.err.log`.

---

### Troubleshooting

| Problem | Fix |
|---|---|
| `snap7.dll not found` | Copy snap7.dll to script dir or System32 |
| `Connection refused` | Check PLC IP in TIA Portal → Device properties → PN interface |
| `Connection timeout` | Confirm dev machine and PLC are on same subnet (e.g. both 192.168.1.x) |
| `DB read error` | DB1 not created yet, or not downloaded to PLC |
| `CPU in STOP` | Put PLC in RUN mode in TIA Portal |
