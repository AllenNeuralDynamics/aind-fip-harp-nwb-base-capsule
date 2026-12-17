"""
Build the fiber connections QC written next to the NWB.

The metric definition must match aind-data-migration-scripts#719, which backfills
the same metric on older assets.
"""

import logging
from datetime import datetime, timezone
from pathlib import Path

from aind_data_schema.core.quality_control import (
    QCMetric,
    QCStatus,
    QualityControl,
    Stage,
    Status,
)
from aind_data_schema_models.modalities import Modality
from aind_qcportal_schema.metric_value import DropdownMetric

METRIC_NAME = "Fiber connections evaluation"
METRIC_DESCRIPTION = (
    "This metric tracks a post-hoc evaluation that was performed to check whether "
    "fiber-to-patch cord connections were incorrectly performed. See the metric value "
    "for a description of what state this asset is in -- the metric is set to PASS if "
    "either no misconnection is suspected or a misconnection was repaired."
)

# Dropdown options and the status each one sets
NO_MISCONNECTION_SUSPECTED = "No misconnection suspected"
METRIC_OPTIONS = {
    NO_MISCONNECTION_SUSPECTED: Status.PASS,
    "Evaluated and no misconnection found": Status.PASS,
    "Evaluated and misconnection repaired": Status.PASS,
    "Evaluated and misconnection could not be repaired, do not use fiber photometry data": Status.FAIL,
    "Requires evaluation": Status.PENDING,
}


def build_fiber_connections_qc(
    roi_to_fiber: dict[int, int], evaluator: str
) -> QualityControl:
    """
    Build one "Fiber connections evaluation" metric per patch cord to fiber
    connection, set to "No misconnection suspected" (PASS).

    Parameters
    ----------
    roi_to_fiber : dict[int, int]
        Mapping of ROI (patch cord) index to fiber index, for the connections
        written to the NWB
    evaluator : str
        Name recorded as the evaluator of the default status

    Returns
    -------
    QualityControl
        Quality control with one metric per connection
    """
    timestamp = datetime.now(timezone.utc)
    metrics = []
    for roi, fiber in sorted(roi_to_fiber.items(), key=lambda item: item[1]):
        fiber_name = f"Fiber {fiber}"
        patch_cord_name = f"Patch Cord {roi}"
        metrics.append(
            QCMetric(
                name=f"{METRIC_NAME} - {fiber_name} ({patch_cord_name})",
                description=METRIC_DESCRIPTION,
                modality=Modality.FIB,
                stage=Stage.RAW,
                value=DropdownMetric(
                    value=NO_MISCONNECTION_SUSPECTED,
                    options=list(METRIC_OPTIONS),
                    status=list(METRIC_OPTIONS.values()),
                ),
                status_history=[
                    QCStatus(
                        evaluator=evaluator,
                        status=METRIC_OPTIONS[NO_MISCONNECTION_SUSPECTED],
                        timestamp=timestamp,
                    )
                ],
                # Same type / group tag keys as the other FIP QC, so these metrics
                # join the merged quality_control.json as their own type. The group
                # says "connection" so it can't clash with other per-fiber groups
                tags={"type": METRIC_NAME, "group": f"{fiber_name} connection"},
            )
        )

    logging.info(f"Built {len(metrics)} fiber connections QC metrics")
    return QualityControl(metrics=metrics, default_grouping=["type", "group"])


def write_qc(quality_control: QualityControl, output_directory: Path) -> None:
    """
    Write quality_control.json to the output directory.

    Parameters
    ----------
    quality_control : QualityControl
        Quality control to write
    output_directory : Path
        Directory to write quality_control.json to
    """
    quality_control.write_standard_file(output_directory=output_directory)
    logging.info(f"Wrote quality_control.json to {output_directory}")
