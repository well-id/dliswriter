from typing import Any, Union, Generator, Optional, Callable
from typing_extensions import Self

import numpy as np

from dliswriter.logical_record.eflr_types.frame import FrameItem
from dliswriter.logical_record.iflr_types import FrameData
from dliswriter.logical_record.iflr_types.frame_data import make_big_endian_dtype
from dliswriter.logical_record.core.logical_record.logical_record_bytes import LogicalRecordBytes
from dliswriter.utils.source_data_wrappers import SourceDataWrapper
from dliswriter.utils.internal.struct_writer import UNORM_OFFSET, ULONG_OFFSET


make_vr_type = Callable[[bytes, int], bytes]  #: function wrapping a logical record segment in a visible record
uvari_range_type = tuple[int, int, int, int, str]

#: frame number ranges with a constant number of bytes of the frame number in UVARI representation:
#: (first frame number, first frame number of the next range, number of bytes, offset added to the value, dtype)
_UVARI_RANGES: tuple[uvari_range_type, ...] = (
    (0, 128, 1, 0, 'u1'),
    (128, 16384, 2, UNORM_OFFSET, '>u2'),
    (16384, 2 ** 30, 4, ULONG_OFFSET, '>u4'),
)

#: approximate max size (in bytes) of a block of visible records produced at once from frame data
_MAX_BLOCK_SIZE = 2 ** 24

#: smallest block size the caller can ask for. Below this value the vectorisation stops paying off
_MIN_BLOCK_SIZE = 2 ** 20


class MultiFrameData:
    """Create a generator for FrameData objects with additional metadata and functionalities.

    Iterate over an instance of MultiFrameData to yield consecutive instances of FrameData according to the provided
    SourceDataObject (specifying numerical data, channel names, data types etc.)
    """

    def __init__(self, frame: FrameItem, data: SourceDataWrapper, chunk_size: Optional[int] = None,
                 chunk_bytes: Optional[int] = None):
        """Initialise MultiFrameData object.

        Args:
            frame       :   FrameObject instance the data refer to.
            data        :   Data (with basic metadata) to be included.
            chunk_size  :   Size (in number of rows) of chunks in which source data should be loaded when iterated over.
            chunk_bytes :   Size (in bytes) of those chunks, converted to a number of rows using the size of one row
                            of this frame's data. Cannot be given together with 'chunk_size'.
        """

        super().__init__()

        self._check_type(frame, FrameItem)
        self._check_type(data, SourceDataWrapper)
        self._check_type(chunk_size, int, type(None))

        if chunk_size is not None and chunk_bytes is not None:
            raise ValueError("'chunk_size' and 'chunk_bytes' cannot both be specified")

        if chunk_bytes is not None:
            chunk_size = data.n_rows_per_chunk(chunk_bytes)

        frame_channel_names = tuple(c.name for c in frame.channels.value)
        data_channel_names = data.dtype.names
        if frame_channel_names != data_channel_names:
            raise ValueError(f"Channel names in data {data_channel_names} "
                             f"do not match channels defined in the frame {frame_channel_names}")

        self._data_source = data
        self._frame = frame

        self._origin_reference: Union[int, None] = self._frame.origin_reference

        self._chunk_rows = chunk_size
        self._i = 0  # keep track of current frame number during iteration
        self._data_item_generator: Union[Generator, None] = None

    @staticmethod
    def _check_type(value: Any, *expected_types: type) -> None:
        """Check that value is an instance of the expected type. If not, raise a TypeError."""

        if not isinstance(value, expected_types):
            tp = '/'.join(t.__name__ for t in expected_types)
            raise TypeError(f"Expected an instance of {tp}; got {type(value)}: {value}")

    @property
    def frame(self) -> FrameItem:
        """FrameObject the data (and FrameData objects) belong to."""

        return self._frame

    def __len__(self) -> int:
        """Number of data rows (= number of FrameData objects that can be created from the provided data)."""

        return self._data_source.n_rows

    def __iter__(self) -> Self:
        """Set up iteration over FrameData objects (to be) defined based on the data."""

        self._i = 0
        self._data_item_generator = self._encoded_rows()
        return self

    def _encoded_rows(self) -> Generator[bytes, None, None]:
        """Yield consecutive data rows, converted to bytes (in chunks, for efficiency)."""

        for chunk in self._data_source.make_chunk_generator(chunk_rows=self._chunk_rows):
            yield from FrameData.encode_rows(chunk)

    def __next__(self) -> FrameData:
        """Return a next FrameData object in the iteration."""

        if not self._data_item_generator:
            raise RuntimeError("Iteration has not been defined")

        if self._i >= self._data_source.n_rows:
            raise StopIteration

        self._i += 1

        return FrameData(
            frame=self._frame,
            frame_number=self._i,
            slots=next(self._data_item_generator),
            origin_reference=self._origin_reference
        )

    def make_visible_records(self, max_lr_segment_size: int, make_visible_record: make_vr_type,
                             max_block_size: Optional[int] = None) \
            -> Generator[tuple[np.ndarray, int], None, None]:
        """Create visible records with all FrameData of the frame, processing whole chunks of data at once with numpy.

        The produced bytes are the same as those obtained by iterating over the object and passing the bytes of each
        FrameData, split into segments, to 'make_visible_record' - but they are produced much faster.

        Args:
            max_lr_segment_size :   Max number of bytes in a logical record segment body (see LogicalRecordBytes).
            make_visible_record :   Function wrapping the bytes of a logical record segment (given with its size)
                                    in a visible record.
            max_block_size      :   Max number of bytes to build at once, clamped to
                                    [_MIN_BLOCK_SIZE, _MAX_BLOCK_SIZE]. If not given, _MAX_BLOCK_SIZE is used.

        Yields:
            2-tuples of:
                np.ndarray  :   1D uint8 array with the bytes of consecutive visible records.
                int         :   Number of FrameData (logical records) represented by these bytes.
        """

        if max_block_size is None:
            block_size = _MAX_BLOCK_SIZE
        else:
            block_size = min(max(max_block_size, _MIN_BLOCK_SIZE), _MAX_BLOCK_SIZE)

        frame_number = 1  # number of the next frame to be processed

        for chunk in self._data_source.make_chunk_generator(chunk_rows=self._chunk_rows):
            n = chunk.shape[0]
            if not n:
                break

            be_dtype = make_big_endian_dtype(chunk.dtype)
            rows = chunk.astype(be_dtype).view(np.uint8).reshape(n, be_dtype.itemsize)

            for start, stop, uvari_range in self._split_by_uvari_size(frame_number, n):
                if uvari_range is None:
                    # frame numbers too large for the vectorised path; let the per-record path handle (or reject) them
                    yield from self._make_visible_records_per_row(
                        rows[start:stop], frame_number + start, max_lr_segment_size, make_visible_record)
                else:
                    yield from self._make_visible_record_blocks(
                        rows[start:stop], frame_number + start, uvari_range, max_lr_segment_size,
                        make_visible_record, block_size)

            frame_number += n

    @staticmethod
    def _split_by_uvari_size(first_frame_number: int, n: int) \
            -> Generator[tuple[int, int, Optional[uvari_range_type]], None, None]:
        """Split n rows into ranges in which the frame numbers are represented by the same number of UVARI bytes.

        Yields:
            Start and stop index of the rows (relative to the first row) and the matching UVARI range
            (None if the frame numbers are too large for any of the ranges).
        """

        start = 0
        while start < n:
            frame_number = first_frame_number + start
            uvari_range = next((r for r in _UVARI_RANGES if r[0] <= frame_number < r[1]), None)
            stop = n if uvari_range is None else min(n, uvari_range[1] - first_frame_number)
            yield start, stop, uvari_range
            start = stop

    def _make_visible_records_per_row(self, rows: np.ndarray, first_frame_number: int, max_lr_segment_size: int,
                                      make_visible_record: make_vr_type) \
            -> Generator[tuple[np.ndarray, int], None, None]:
        """Create visible records for the provided rows (big-endian bytes) one FrameData at a time."""

        for i, row in enumerate(rows):
            fd = FrameData(self._frame, first_frame_number + i, row.tobytes(), origin_reference=self._origin_reference)
            vrs = b''.join(make_visible_record(segment, size)
                           for segment, size in fd.represent_as_bytes().make_segments(max_lr_segment_size))
            yield np.frombuffer(vrs, dtype=np.uint8), 1

    def _make_visible_record_blocks(self, rows: np.ndarray, first_frame_number: int, uvari_range: uvari_range_type,
                                    max_lr_segment_size: int, make_visible_record: make_vr_type,
                                    max_block_size: int) \
            -> Generator[tuple[np.ndarray, int], None, None]:
        """Create visible records for rows (big-endian bytes) whose frame numbers all have the same UVARI size.

        All the logical records then have the same size, and hence the same segments and headers. The layout is taken
        from the visible records made (in the usual way) from a dummy logical record body of that size; the bytes
        of the actual bodies are then copied into the body positions of that template, for many rows at once.
        """

        obname = self._frame.obname
        _, _, uvari_size, uvari_offset, uvari_dtype = uvari_range
        n_obname = len(obname)
        body_size = n_obname + uvari_size + rows.shape[1]

        template, body_positions = self._make_template(body_size, max_lr_segment_size, make_visible_record)
        single_segment = len(body_positions) == 1

        rows_per_block = max(1, max_block_size // template.size)

        for block_start in range(0, rows.shape[0], rows_per_block):
            block_rows = rows[block_start:block_start + rows_per_block]
            n = block_rows.shape[0]

            out = np.empty((n, template.size), dtype=np.uint8)
            out[:] = template

            if single_segment:
                out_pos = body_positions[0][0]
                body = out[:, out_pos:out_pos + body_size]  # fill the body in place
            else:
                body = np.empty((n, body_size), dtype=np.uint8)

            first = first_frame_number + block_start
            frame_numbers = np.arange(first, first + n, dtype=np.int64) + uvari_offset
            body[:, :n_obname] = np.frombuffer(obname, dtype=np.uint8)
            body[:, n_obname:n_obname + uvari_size] = \
                frame_numbers.astype(uvari_dtype).view(np.uint8).reshape(n, uvari_size)
            body[:, n_obname + uvari_size:] = block_rows

            if not single_segment:
                for out_pos, body_pos, length in body_positions:
                    out[:, out_pos:out_pos + length] = body[:, body_pos:body_pos + length]

            yield out.reshape(-1), n

    @staticmethod
    def _make_template(body_size: int, max_lr_segment_size: int, make_visible_record: make_vr_type) \
            -> tuple[np.ndarray, list[tuple[int, int, int]]]:
        """Make visible records from a dummy FrameData body of given size and find where the body bytes are placed.

        Returns:
            2-tuple of:
                np.ndarray  :   uint8 array with the bytes of the visible record(s) made from a body of zeros.
                list        :   For each segment: position of the segment body in the template, position of these
                                bytes in the logical record body, and their number.
        """

        lrb = LogicalRecordBytes(bytes(body_size), lr_type_struct=FrameData.lr_type_struct, is_eflr=False)

        parts = []
        body_positions = []
        out_pos = 0
        body_pos = 0
        for segment, segment_size in lrb.make_segments(max_lr_segment_size):
            has_padding = bool(segment[2] & 1)  # last bit of the segment attributes byte
            length = segment_size - 4 - int(has_padding)  # without the segment header and the padding byte
            body_positions.append((out_pos + 8, body_pos, length))  # 4 bytes of VR header + 4 of segment header

            vr = make_visible_record(segment, segment_size)
            parts.append(vr)
            out_pos += len(vr)
            body_pos += length

        if body_pos != body_size:
            raise RuntimeError(f"Segments cover {body_pos} bytes of the logical record body instead of {body_size}")

        return np.frombuffer(b''.join(parts), dtype=np.uint8), body_positions
