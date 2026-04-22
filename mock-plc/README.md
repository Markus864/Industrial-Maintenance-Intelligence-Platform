# TIA Portal Mock PLC Project

**Phase 1 Deliverable — Weeks 1-8**

This directory contains the TIA Portal V18 project for simulating 2 pilot machines with 8 fault scenarios each, for use with the TIA Portal Simulator during development and testing.

## Machines

| Machine | Asset ID | Description |
|---|---|---|
| Machine 1 | TBD — confirmed Week 2 | Pilot Machine 1 |
| Machine 2 | TBD — confirmed Week 2 | Pilot Machine 2 |

> Asset IDs are confirmed by client at project kickoff (Week 2 dependency per SOW).

## Fault Scenarios (per machine)

| # | Fault Code | Description |
|---|---|---|
| 1 | `E_STOP` | E-Stop triggered |
| 2 | `OVER_TEMP` | Over-temperature alarm |
| 3 | `PRESSURE_FAULT` | Pressure fault |
| 4 | `CONVEYOR_JAM` | Conveyor jam |
| 5 | `DRIVE_FAULT` | Drive fault |
| 6 | `SENSOR_LOSS` | Sensor loss |
| 7 | `COMMS_TIMEOUT` | Communications timeout |
| 8 | `POWER_CYCLE` | Power cycle event |

## Usage

1. Open project in TIA Portal V18+
2. Start TIA Portal Simulator
3. Use the provided HMI simulation panel to trigger fault scenarios
4. The S7 poller (edge-services/plc-poller) connects to the simulated PLC at `127.0.0.1` rack 0 slot 1

## Files

- `IMIP_MockPLC.ap18` — TIA Portal V18 project archive (added by Controls Engineer, Phase 1)
- `fault_db_map.json` — Maps fault codes to DB register addresses (added Phase 1)
