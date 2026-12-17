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
    get_roi_to_fiber_mapping,
    add_fiber_data_to_nwb,
    deal_with_nans,
)
from util.add_info_to_nwb import add_info_to_nwb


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


def get_directory_size(directory: Path) -> int:
    """
    Total size in bytes of all files under a directory, recursively
    """
    return sum(f.stat().st_size for f in directory.rglob("*") if f.is_file())


def get_largest_directory(directories: list[Path]) -> Path:
    """
    Returns the directory with the largest total size
    """
    return max(directories, key=get_directory_size)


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

    fiber_directory = get_largest_directory(fiber_directories)
    if len(fiber_directories) > 1:
        logging.info(
            f"Multiple fiber directories found {fiber_directories}. "
            f"Using largest: {fiber_directory}"
        )

    logging.info("Standard file format detected")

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

    logging.info("Pipeline stage completed", extra={"event_type": "stage_complete"})

if __name__ == "__main__":
    try:
        run()
    except Exception as e:
        logging.exception("Pipeline stage failed", extra={"event_type": "stage_error"})

