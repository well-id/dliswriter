Changelog
=========

Version 1.3.0
-------------
**Faster writing, bounded memory, and fixes to multi-logical-file and Path objects**

Performance

* Build the visible records of a frame's data in whole chunks with numpy instead of one Frame Data record
  at a time. Writing a DLIS file is 4-10 times faster - contribution by @fbordignon.
* Bound the input and output chunk sizes by default. ``input_chunk_bytes`` now defaults to
  ``DEFAULT_INPUT_CHUNK_BYTES`` (16 MiB) instead of loading the whole data table at once, and ``output_chunk_size``
  defaults to ``DEFAULT_OUTPUT_CHUNK_SIZE`` (4 MiB) instead of 4 GiB. Both values were chosen by measuring write
  time and peak memory over data tables of different widths. Peak memory drops by 2-6 times. No measured case
  is slower. Passing ``None`` for either now selects the default
  (`#11 <https://github.com/well-id/dliswriter/issues/11>`_).

Fixes

* Give each Logical File its own registry of EFLR sets. The registry was shared by the whole physical file, so in a
  file with more than one Logical File every Logical File tried to write the Frame Data of all frames and the write
  failed with "No dataset ... found in the source data". The default origin reference of the second and later
  Logical Files was also taken from the first one - contribution by @fbordignon.
* Honour ``from_idx`` and ``to_idx`` in ``NumpyDataWrapper.load_chunk``. When the target data type matched the
  source array's data type, the chunk was sliced from the source directly and both indices were ignored, so
  ``DLISFile.write(data=<structured array>, from_idx=...)`` wrote the wrong rows - contribution by @fbordignon.
* Count ``copy_number`` of an ``EFLRItem`` over all ``EFLRSet`` instances of its type in the Logical File.
  Two items of the same type and name in sets with different ``set_name`` previously got the same copy number,
  which made references to them ambiguous (`#19 <https://github.com/well-id/dliswriter/issues/19>`_).
* Yield no segments for a logical record with an empty body instead of raising.

New features

* Add an ``input_chunk_bytes`` argument to ``DLISFile.write``, expressing the size of the input data chunks in bytes.
  Each frame translates it to a number of rows using the size of one row of its own data, so one value suits data
  tables of different widths (`#12 <https://github.com/well-id/dliswriter/issues/12>`_).
* Add a ``show_progress`` argument to ``DLISFile.write`` to switch off the progress bar
  (`#49 <https://github.com/well-id/dliswriter/issues/49>`_).
* Accept a ``ChannelItem`` as the value of the ``borehole_depth``, ``vertical_depth``, ``radial_drift``,
  ``angular_drift``, and ``time`` attributes of :ref:`Path`. Each of them either states a constant coordinate
  or references the :ref:`Channel` recording it (`#17 <https://github.com/well-id/dliswriter/issues/17>`_).
* Accept a ``datetime`` object or a date-time string as the value of the ``time`` attribute of :ref:`Path`
  (`#18 <https://github.com/well-id/dliswriter/issues/18>`_).
* Shorten the warning issued for a unit which the standard does not list. The full list of the allowed units
  is still named in the error raised in high-compatibility mode
  (`#48 <https://github.com/well-id/dliswriter/issues/48>`_).

API changes and deprecations

* ``len()`` of ``SizedGenerator`` is now the number of items the generator yields. It used to be the number of
  logical records those items stand for, which is now the ``n_records`` attribute.
* ``SourceDataWrapper.make_chunked_generator`` is deprecated and will be removed in a future release.
  Use ``make_chunk_generator`` and iterate over the yielded chunks instead.
* The ``input_chunk_size`` argument of ``DLISFile.write``, expressing the input chunk size as a number of rows,
  is deprecated and will be removed in a future release. Use ``input_chunk_bytes`` instead
  (`#12 <https://github.com/well-id/dliswriter/issues/12>`_).

Packaging

* Support Python 3.13 and 3.14. Continuous integration now tests every supported version, 3.9 to 3.14.
* Set the development status to *Production/Stable*.
* Declare the licence as the SPDX expression ``MIT``, replacing the deprecated ``License ::`` classifier
  (`PEP 639 <https://peps.python.org/pep-0639/>`_).
* Read the package version from ``src/dliswriter/__init__.py`` alone, instead of repeating it in
  ``pyproject.toml`` and the documentation configuration.
* Remove the build configuration left over from setuptools, which the hatchling backend ignored.

Documentation

* Describe why some viewers show a :ref:`Path` object as an empty :ref:`Frame`, and that the written file is
  correct (`#16 <https://github.com/well-id/dliswriter/issues/16>`_).
* Describe how the items of several ``EFLRSet`` instances of one type share a name space, and why the File Header
  Set carries no set name (`#39 <https://github.com/well-id/dliswriter/issues/39>`_).
* Update Sphinx and drop the deprecated, archived ``readthedocs-sphinx-search`` extension.

Version 1.2.0
-------------
* Opening dlis files with `dlisio` and re-writing them with `dliswriter` - contribution by @ltbrizolara.

Version 1.1.1
-------------
* `well_id` now set as `TextAttribute` - contribution by @ltbrizolara.

Version 1.1.0
-------------
* Allow writing multiple logical files - contribution by @ltbrizolara.

Version 1.0.1
-------------
* Project logo visibility fix for PyPI.

Version 1.0.0
-------------
**First public release!**

* Specified licence for the project: `MIT <https://choosealicense.com/licenses/mit/>`_.
* Added README badges for an appearance boost.
* Completed docs wherever they were missing.
* Designed the `logo <https://github.com/well-id/dliswriter/blob/master/logo.png>`_.
* Lowered minimum required Python version to 3.9.
* Limited the number of dependencies.


Version 0.0.10
--------------
**High-compatibility mode**

* Added *high-compatibility mode* in the form of a context manager. All potential issues are raised as errors.
* Described potential compatibility issues in different DLIS viewers.
* Implemented additional checks on the channels and data of channels in frames and frame index.
* Added :ref:`DLIS Enums` for more robust value checks where a set of allowed values is pre-defined.
* Re-factored and updated documentation.


Version 0.0.9
-------------
**Multiple Origins, processing input files, documentation**

* Added the possibility to have multiple Origin objects in the created file.
  The first added Origin is automatically used as the *defining Origin* of the file, but an alternative Origin reference
  can be set for each created DLIS object. See ``examples/create_synth_dlis.py``.
* Made ``file_set_number`` an optional argument for creating Origin;
  instead, it's generated randomly in accordance with the RP66 standard.
* Added scripts to write data from .xls/.xlsx, .csv, and .las files to a basic DLIS
  (in addition to the preexisting .h5/.hdf5 converter).
  See the ``dlis_writer/file_format_converter`` subpackage
  and the related example: ``examples/create_dlis_from_data.py``.
* Added quotes from RP66 to docstrings of ``add_<object>`` methods of ``DLISFile``.
* Implemented additional restrictions specified by the standard - e.g. dimensionality of values, number of zones vs
  number of values, number of axis coordinates vs dimension/value, etc.
* Added the possibility for LongName objects to be referenced by Channel, Computation, and Parameter.


Version 0.0.8
-------------
**API improvements & fixes**

* Removed representation code setters from ``Attribute``.
* More value type and representation code (repr code inferred from value) checks.
* Setting up ``Attribute`` values and units together using ``dict`` or a new ``AttrSetup`` class.
* ``DLISFile``: ``add_origin`` method; origin instance or setup keywords no longer accepted in ``DLISFile`` init.
* Support for defining multiple dlis files within one session (script).
* Removed logging formatting from library root.
* Exposed most frequently needed objects for import from library root (``from dlis_writer import ...``).
* Explicit init arguments and docstrings for most frequently used classes.
* Saving date-time in GMT rather than 'local time'.
* Passing file header and storage unit label initialisation arguments directly to ``DLISFile``.
* General refactoring & typing fixes.

Version 0.0.7
-------------
**Equivalent (parallel) frames**

* Made it easier to add frames with the same set of channel (dataset) names, but separate data - e.g.
  two of each: DEPTH, RPM, and AMPLITUDE, coming from two separate measurements, associated with relevant frames
  (FRAME_1, FRAME_2). See ``examples/create_dlis_equivalent_frames.py``.


Version 0.0.6
-------------
**Representation codes**

* Fixed representation codes for numpy dtypes.
* Tests & improvements for utils (repr code converter, source data wrappers, etc.).


Version 0.0.5
-------------
**Cleanup**

* Some name changes, restructuring.
* Updated README.


Version 0.0.4
-------------
**All DLIS objects added**

* Exposed all types of DLIS objects (WellReferencePoint, Group, Message, etc.)
  in ``DLISFile`` through ``add_<object>`` methods (e.g. ``add_group``).


Version 0.0.3
-------------
**Instantiating ELFRObjects directly**

* Each ``EFLRObject`` (later renamed to ``EFLRItem``) can be initialised directly by calling the constructor
  of the relevant class (before they were initialised through the corresponding ``EFLR``, later renamed to ``EFLRSet``).


Version 0.0.2
-------------
**More DLIS objects**

* Added support for more objects (Zone, Splice, Axis) to the ``DLISFile``.


Version 0.0.1
-------------
**First release**

* New structure of the repository, compliant with WellID standards.
