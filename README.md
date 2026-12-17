# Fiber NWB Packaging Capsule


FiberPhotometry Capsule which appends to an NWB subject file. Adds FiberPhotometry information if present.

[Capsule link here](https://codeocean.allenneuraldynamics.org/capsule/3393406/tree)

NOTE: This capsule is in development with the file format standards for Fiber Photometry defined here: [Fiber Photometry Acquisition File Standards](https://github.com/AllenNeuralDynamics/aind-file-standards/blob/main/docs/modalities/fip.md).

### Input and Output
The input to this capsule is the raw data (see file formats link for more details). The capsule will then output a NWB file with the raw fiber data added to the NWB. Under the `acquisition` field in the NWB, the following should be present as of now (note: this is subject to change depending on feedback for naming, what to store, etc.):
### 📑 TimeSeries
- `G_0`
- `G_1`
- `G_2`
- `G_3`
- `Iso_0`
- `Iso_1`
- `Iso_2`
- `Iso_3`
- `R_0`
- `R_1`
- `R_2`
- `R_3`

Where G (green), R (red), and Iso are the respective channels with 4-fiber connections 0-indexed. The number is the fiber index, not the ROI index. Only fibers that were recorded are written. Each timeseries module has timestamps (on the HARP clock) and the data. See the file standards link above for more details on raw data acquisition.

### ROI to fiber mapping
The CSV columns are ROIs (`ROI_<n>`, or `Fiber_<n>` in older sessions). Each ROI is mapped to a fiber using the `Patch Cord <n>` → `Fiber <m>` connections in `acquisition.json`, where patch cord `n` is ROI `n`. ROIs without a connection are left out of the NWB. ROIs assigned to fibers that are not implanted according to `procedures.json` are also left out. The capsule raises an error if `procedures.json` is missing, if it has no implanted fibers, or if `acquisition.json` has no patch cord connections.

### Quality control
Every run with ROI to fiber mapping writes a `quality_control.json` next to the NWB. It has one "Fiber connections evaluation" metric per patch cord to fiber connection written to the NWB, set to "No misconnection suspected" (PASS). The metric matches the one defined in [aind-data-migration-scripts#719](https://github.com/AllenNeuralDynamics/aind-data-migration-scripts/issues/719).

To fix a misconnection, edit the connections in `acquisition.json` and rerun:
- Confirmed swap: correct the connection. The rerun maps each ROI to the correct fiber.
- Unconfirmed swap: remove the connection. The rerun leaves that fiber out of the NWB and the QC file.

After the rerun, record what was done in the QC portal on the new asset. When removing a connection, note the patch cord and its original fiber.

### Skipping ROI to fiber mapping
Set `--skip_roi_mapping 1` (default `0`) to write every ROI column without mapping, keyed by ROI index (`G_<n>` is ROI `n`, not fiber `n`). `procedures.json` is not required and no `quality_control.json` is written. Use this only for private runs, such as diagnosing a suspected misconnection: the output is not mapped to fibers.
