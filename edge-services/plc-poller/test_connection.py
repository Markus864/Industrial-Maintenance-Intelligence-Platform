"""
PLC Connection Test Script
Run this on your dev machine to verify python-snap7 can reach the S7-300.

Usage:
    pip install python-snap7
    python test_connection.py --ip 192.168.1.x

For S7-300: rack=0, slot=2 (default)
For S7-1200/1500: rack=0, slot=1
"""
import argparse
import sys

try:
    import snap7
    from snap7.util import get_bool, get_int, get_real
    from snap7.types import Areas
except ImportError:
    print("ERROR: python-snap7 not installed.")
    print("Run: pip install python-snap7")
    print()
    print("Also requires the native snap7 library:")
    print("  Linux:   sudo apt-get install libsnap7-1  OR  pip install python-snap7[cli]")
    print("  Windows: download snap7.dll from https://snap7.sourceforge.net/")
    sys.exit(1)


def test_connection(ip: str, rack: int, slot: int) -> snap7.client.Client | None:
    client = snap7.client.Client()
    print(f"\nConnecting to PLC at {ip} (rack={rack}, slot={slot})...")
    try:
        client.connect(ip, rack, slot)
    except Exception as e:
        print(f"  FAILED: {e}")
        print()
        print("Troubleshooting:")
        print("  1. Can you ping the PLC?  →  ping", ip)
        print("  2. Is port 102 open?      →  nc -zv", ip, "102")
        print("  3. Check PLC IP in TIA Portal: Device properties → PROFINET interface → IP address")
        print("  4. S7-300: confirm slot=2. S7-1200/1500: use slot=1")
        print("  5. S7-1200/1500 need 'PUT/GET' communication enabled in TIA Portal:")
        print("     PLC properties → Protection & Security → Connection mechanisms → Allow PUT/GET")
        return None

    print(f"  Connected!")
    return client


def read_cpu_info(client: snap7.client.Client):
    print("\nCPU Info:")
    try:
        info = client.get_cpu_info()
        print(f"  Module type name : {info.ModuleTypeName.decode().strip()}")
        print(f"  Serial number    : {info.SerialNumber.decode().strip()}")
        print(f"  AS name          : {info.ASName.decode().strip()}")
        print(f"  Module name      : {info.ModuleName.decode().strip()}")
        print(f"  Copyright        : {info.Copyright.decode().strip()}")
    except Exception as e:
        print(f"  Could not read CPU info: {e}")


def read_cpu_state(client: snap7.client.Client):
    print("\nCPU State:")
    try:
        state = client.get_cpu_state()
        state_map = {0: "Unknown", 1: "RUN", 2: "STOP", 3: "RUN_PROTECTED"}
        print(f"  State: {state_map.get(state, state)}")
    except Exception as e:
        print(f"  Could not read CPU state: {e}")


def list_data_blocks(client: snap7.client.Client, max_db: int = 20):
    """Try to identify which DBs exist (by attempting a 0-byte read)."""
    print(f"\nScanning for Data Blocks (DB1–DB{max_db}):")
    found = []
    for db_num in range(1, max_db + 1):
        try:
            client.db_read(db_num, 0, 1)
            found.append(db_num)
            print(f"  DB{db_num}: EXISTS")
        except Exception:
            pass
    if not found:
        print("  No DBs found (or none accessible)")
    return found


def read_db_sample(client: snap7.client.Client, db_num: int, size: int = 32):
    """Read and hex-dump the first bytes of a DB."""
    print(f"\nDB{db_num} — first {size} bytes (hex):")
    try:
        data = client.db_read(db_num, 0, size)
        for i in range(0, len(data), 16):
            chunk = data[i:i+16]
            hex_str = " ".join(f"{b:02X}" for b in chunk)
            print(f"  [{i:04d}]  {hex_str}")
    except Exception as e:
        print(f"  Could not read DB{db_num}: {e}")


def read_markers(client: snap7.client.Client, size: int = 16):
    """Read the first N bytes of the Merker (M) area."""
    print(f"\nMerker area — first {size} bytes:")
    try:
        data = client.read_area(Areas.MK, 0, 0, size)
        hex_str = " ".join(f"{b:02X}" for b in data)
        print(f"  {hex_str}")
        print()
        print("  Bit breakdown (M0.0 – M1.7):")
        for byte_idx in range(min(2, size)):
            byte_val = data[byte_idx]
            for bit_idx in range(8):
                val = (byte_val >> bit_idx) & 1
                print(f"    M{byte_idx}.{bit_idx} = {val}")
    except Exception as e:
        print(f"  Could not read Merker area: {e}")


def main():
    parser = argparse.ArgumentParser(description="S7-300 connection test for IMIP project")
    parser.add_argument("--ip", required=True, help="PLC IP address (e.g. 192.168.1.5)")
    parser.add_argument("--rack", type=int, default=0, help="Rack number (default: 0)")
    parser.add_argument("--slot", type=int, default=2, help="Slot number (default: 2 for S7-300, use 1 for S7-1200/1500)")
    parser.add_argument("--scan-dbs", action="store_true", help="Scan for existing data blocks")
    parser.add_argument("--read-db", type=int, help="Read first 32 bytes of a specific DB number")
    parser.add_argument("--read-markers", action="store_true", help="Read Merker (M) area")
    args = parser.parse_args()

    client = test_connection(args.ip, args.rack, args.slot)
    if not client:
        sys.exit(1)

    read_cpu_info(client)
    read_cpu_state(client)

    if args.scan_dbs:
        list_data_blocks(client)

    if args.read_db:
        read_db_sample(client, args.read_db)

    if args.read_markers:
        read_markers(client)

    client.disconnect()
    print("\nDisconnected. Connection test complete.")


if __name__ == "__main__":
    main()
