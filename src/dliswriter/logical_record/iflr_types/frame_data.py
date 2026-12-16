import numpy as np
from typing import TYPE_CHECKING, Optional, Union, Generator

from dliswriter.logical_record.core.iflr import IFLR
from dliswriter.utils.internal.struct_writer import write_struct_uvari
from dliswriter.utils.internal.internal_enums import IFLRType

if TYPE_CHECKING:
    from dliswriter.logical_record.eflr_types.frame import FrameItem


class FrameData(IFLR):
    """Model FrameData - an Implicitly Formatted Logical Record meant for storing numerical data.

    Each FrameData record begins with a reference to the FrameObject that it belongs to.
    """

    logical_record_type = IFLRType.FDATA

    def __init__(self, frame: "FrameItem", frame_number: int, slots: Union[np.ndarray, np.void, bytes],
                 origin_reference: Optional[int] = None):
        """Initialise a FrameData.

        Args:
            frame               :   The frame that the data belongs to.
            frame_number        :   Index of the frame, i.e. index (starting from 1) of the row of data.
            slots               :   Data belonging to the object. It should be a row of a structured numpy array
                                    with consecutive items corresponding to the channels in the frame,
                                    or the same row already converted to big-endian bytes
                                    (see 'encode_rows', which does this efficiently for many rows at once).
            origin_reference    :   Origin reference for the object.
        """

        super().__init__()

        self._frame = frame
        self._frame_number = frame_number
        self._slots = slots

        self.origin_reference = origin_reference

    def _make_body_bytes(self) -> bytes:
        """Create bytes describing the body of the FrameData object.

        This includes: reference to the parent frame, placement of the FrameData object (the index), and the data.
        """

        slots = self._slots
        if not isinstance(slots, bytes):
            slots = np.asarray(slots).astype(make_big_endian_dtype(slots.dtype)).tobytes()

        return b''.join((self._frame.obname, write_struct_uvari(self._frame_number), slots))

    @staticmethod
    def encode_rows(chunk: np.ndarray) -> Generator[bytes, None, None]:
        """Convert rows of a structured numpy array to big-endian bytes, as needed for the 'slots' of FrameData.

        The conversion is done for the whole array at once, which is much faster than converting row by row.
        """

        be_dtype = make_big_endian_dtype(chunk.dtype)
        row_size = be_dtype.itemsize
        bts = chunk.astype(be_dtype).tobytes()
        for i in range(0, len(bts), row_size):
            yield bts[i:i + row_size]


def make_big_endian_dtype(dtype: np.dtype) -> np.dtype:
    """Create a packed (no padding between fields), big-endian version of the provided (structured) numpy dtype.

    DLIS stores numbers in big-endian format, irrespective of the byte order of the source data.
    """

    if dtype.names is None or dtype.fields is None:
        return dtype.newbyteorder('>')

    fields = dtype.fields
    return np.dtype([(name, fields[name][0].newbyteorder('>')) for name in dtype.names])
