from collections.abc import Sequence
from typing import Generator, Optional, Union, Any


class SizedGenerator(Sequence):
    """Wrap a generator with a pre-defined number of elements."""

    def __init__(self, generator: Generator, size: int, n_records: Optional[int] = None) -> None:
        """Initialise SizedGenerator.

        Args:
            generator   :   Generator to be wrapped.
            size        :   Number of items the generator yields.
            n_records   :   Number of logical records those items stand for. Equal to size unless some items
                            represent multiple records. Defaults to size.
        """

        self._generator = generator
        self._size = size
        self._n_records = size if n_records is None else n_records

    @property
    def n_records(self) -> int:
        """Number of logical records represented by the yielded items."""

        return self._n_records

    def __len__(self) -> int:
        return self._size

    def __iter__(self) -> Generator:
        yield from self._generator

    def __getitem__(self, index: Union[int, slice]) -> Any:
        raise NotImplementedError("SizedGenerator does not support item access")
