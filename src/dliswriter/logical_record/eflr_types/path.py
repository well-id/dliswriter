import logging
from typing import Any

from dliswriter.logical_record.core.eflr import EFLRSet, EFLRItem
from dliswriter.logical_record.eflr_types.frame import FrameSet
from dliswriter.logical_record.eflr_types.channel import ChannelSet
from dliswriter.logical_record.eflr_types.well_reference_point import WellReferencePointSet
from dliswriter.utils.internal.internal_enums import EFLRType
from dliswriter.logical_record.core.attribute import EFLRAttribute, EFLROrNumericAttribute, NumericAttribute


logger = logging.getLogger(__name__)


class PathItem(EFLRItem):
    """Model an object being part of Path EFLR."""

    parent: "PathSet"

    def __init__(self, name: str, parent: "PathSet", **kwargs: Any) -> None:
        """Initialise PathItem.

        Args:
            name        :   Name of the PathItem.
            parent      :   Parent PathSet of this PathItem.
            **kwargs    :   Values of to be set as characteristics of the PathItem Attributes.
        """

        self.frame_type = EFLRAttribute('frame_type', object_class=FrameSet)
        self.well_reference_point = EFLRAttribute('well_reference_point', object_class=WellReferencePointSet)
        self.value = EFLRAttribute('value', object_class=ChannelSet, multivalued=True)
        # the coordinate attributes below either state a constant value or reference the Channel recording it
        self.borehole_depth = EFLROrNumericAttribute('borehole_depth', object_class=ChannelSet)
        self.vertical_depth = EFLROrNumericAttribute('vertical_depth', object_class=ChannelSet)
        self.radial_drift = EFLROrNumericAttribute('radial_drift', object_class=ChannelSet)
        self.angular_drift = EFLROrNumericAttribute('angular_drift', object_class=ChannelSet)
        self.time = EFLROrNumericAttribute('time', object_class=ChannelSet, allow_dtime=True)
        self.depth_offset = NumericAttribute('depth_offset')
        self.measure_point_offset = NumericAttribute('measure_point_offset')
        self.tool_zero_offset = NumericAttribute('tool_zero_offset')

        super().__init__(name, parent=parent, **kwargs)


class PathSet(EFLRSet):
    """Model Path EFLR."""

    set_type = 'PATH'
    logical_record_type = EFLRType.FRAME
    item_type = PathItem


PathItem.parent_eflr_class = PathSet
