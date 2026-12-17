"""top level run script"""

import argparse
import glob
import json
import logging
import os
import shutil
from pathlib import Path
from typing import Optional

from hdmf_zarr import NWBZarrIO
from log_schema import setup_logging
from pydantic import Field
from pydantic_settings import BaseSettings

from aind_nwb_utils.utils import create_base_nwb_file
from util.add_fiber_to_nwb import (
    get_fiber_data_by_channel,
    get_largest_recording_segment,
    get_roi_to_fiber_mapping,
    add_fiber_data_to_nwb,
    deal_with_nans,
)
from util.add_info_to_nwb import add_info_to_nwb
from util.qc import build_fiber_connections_qc, write_qc


class FiberSettings(BaseSettings, cli_parse_args=True):
    """
    Settings for Fiber Photometry
    """

    input_directory: Path = Field(
        default=Path("/data"), description="Directory where data is"
    )
    output_directory: Path = Field(
        default=Path("/results/"), description="Output directory"
    )
    # int, not bool, because the Code Ocean app panel has no bool parameter type
    skip_roi_mapping: int = Field(
        default=0,
        ge=0,
        le=1,
        description=(
            "1 to write every ROI, keyed by ROI index, without mapping ROIs to fibers. "
            "No quality_control.json is written. For private runs only. 0 (default) to map."
        ),
    )

def run() -> None:
    """
    Entrypoint for execution
    """
    settings = FiberSettings()
    fiber_fp = settings.input_directory / "fiber_raw_data"
    # Load subject data
    subject_json_path =  fiber_fp / "subject.json"
    with subject_json_path.open("r") as f:
        subject_data = json.load(f)

    subject_id = subject_data.get("subject_id", None)

    # Load data description
    data_description_path = fiber_fp / "data_description.json"
    with data_description_path.open("r") as f:
        date_data = json.load(f)

    session_path = fiber_fp / "acquisition.json"
    with session_path.open("r") as f:
        session_data = json.load(f)
    date = session_data["acquisition_start_time"]

    asset_name = date_data["name"]
    ### logging setup
    process_name = os.getenv("PROCESS_NAME", "aind-fip-harp-base-nwb")
    pipeline_name = os.getenv("PIPELINE_NAME", "")
    setup_logging(
        (Path(__file__).parent / "util" / "logging.yml").as_posix(),
        model={
            "acquisition_name": asset_name,
            "process_name": process_name,
            "pipeline_name": pipeline_name    
        },
    )
    logging.info("Begin processing...", extra={"event_type": "stage_start"})
    logging.info(f"Fiber Settings, {settings.model_dump()}")
    nwb_filename = "nwb.zarr"

    base_nwb_file = create_base_nwb_file(fiber_fp)

    if not [i for i in fiber_fp.glob("fib/")]:
        raise ValueError("No fiber data detected")

    fiber_directories = [i for i in fiber_fp.glob("fib/*") if i.is_dir()]
    if not fiber_directories:
        raise FileNotFoundError("No fiber data found. Check asset")

    if len(fiber_directories) > 1:
        fiber_directory = get_largest_recording_segment(fiber_directories)
        logging.info(
            f"Multiple fiber directories found {fiber_directories}. "
            f"Using largest recording segment: {fiber_directory}"
        )
    else:
        fiber_directory = fiber_directories[0]

    logging.info("Standard file format detected")

    if bool(settings.skip_roi_mapping):
        logging.warning(
            "Skipping ROI to fiber mapping. Every ROI is written, keyed by ROI index"
        )
        roi_to_fiber = None
    else:
        procedures_path = fiber_fp / "procedures.json"
        if not procedures_path.exists():
            raise FileNotFoundError(
                "Procedures JSON missing. Cannot check ROIs against implanted fibers"
            )
        with procedures_path.open("r") as f:
            procedures_data = json.load(f)

        roi_to_fiber = get_roi_to_fiber_mapping(session_data, procedures_data)

    fiber_channel_data = get_fiber_data_by_channel(fiber_directory, roi_to_fiber)
    if not fiber_channel_data:
        raise ValueError("No fiber data left after mapping ROIs to fibers")
    fiber_channel_data_cleaned_for_nans = deal_with_nans(fiber_channel_data)
    nwbfile = add_fiber_data_to_nwb(
        base_nwb_file, fiber_channel_data_cleaned_for_nans
    )

    nwbfile = add_info_to_nwb(nwbfile, fiber_fp)

    with NWBZarrIO(path=(settings.output_directory / nwb_filename).as_posix(), mode="w") as io:
        io.write(nwbfile)

        logging.info("Successfully wrote NWB file.")

    if roi_to_fiber is not None:
        # Only the connections whose fiber made it into the NWB, so QC matches the data
        written_fibers = {
            int(key[key.index("_") + 1 :]) for key in fiber_channel_data_cleaned_for_nans
        }
        written_connections = {
            roi: fiber for roi, fiber in roi_to_fiber.items() if fiber in written_fibers
        }
        quality_control = build_fiber_connections_qc(
            written_connections, evaluator=process_name
        )
        write_qc(quality_control, settings.output_directory)

    logging.info("Pipeline stage completed", extra={"event_type": "stage_complete"})

if __name__ == "__main__":
    try:
        run()
    except Exception as e:
        logging.exception("Pipeline stage failed", extra={"event_type": "stage_error"})

