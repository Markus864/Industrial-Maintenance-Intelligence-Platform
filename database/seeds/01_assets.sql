-- Seed: asset matching the example PLC config (machines.json)
-- Run after migrations: psql -U imip_user -d imip_dev -f 01_assets.sql

INSERT INTO assets (emaint_asset_id, name, description, location, plc_ip_address, plc_rack, plc_slot)
VALUES (
    'MACHINE-001',
    'Demo PLC — CPU 319-3 PN/DP',
    'Siemens S7-300 CPU 319-3 PN/DP (6ES7-318-3EL00-0AB0). Validated with all 8 fault scenarios.',
    'Plant Floor — Bay 1',
    '192.168.1.100',
    0,
    2
)
ON CONFLICT (emaint_asset_id) DO NOTHING;
