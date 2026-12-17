.. _EFLRSet and EFLRItem:

EFLRSet and EFLRItem
~~~~~~~~~~~~~~~~~~~~
The implementation of the :ref:`ELFRs <EFLRs>` is split over two separate classes: ``EFLRSet`` and ``EFLRItem``.
For the different schemes (as mentioned above), subclasses of both ``EFLRSet`` and ``EFLRItem`` are defined,
e.g. ``ChannelSet`` and ``ChannelItem``, ``FrameSet`` and ``FrameItem``, etc.

``EFLRItem`` is e.g. a single :ref:`Channel`, :ref:`Frame`, or :ref:`Axis`.
It has its own name (the first positional argument when initialising the object)
and a number of attributes (instances of :ref:`the Attribute class <Attribute>`), pre-defined by the standard.
For example, for a Channel, these attributes include: units, dimension, representation code,
minimum and maximum value, and others.

``EFLRSet`` can be viewed as a collection of ``EFLRItem`` instances.
Because a specific subclass of ``EFLRSet`` (e.g. ``ChannelSet``)
can only contain instances of a specific subclass of ``EFLRItem`` (e.g. ``ChannelItem``),
all ``EFLRItem``\ s added to an ``EFLRSet`` will have exactly the same set of attribute types.
Therefore, an ``EFLRSet`` can be viewed as a table of ``EFLRItem``\ s, with attribute names as table header
and individual ``EFLRItem`` with their attribute values as rows in that table.

As shown in the :ref:`LR types diagram` before, it is ``EFLRSet``, not ``EFLRItem``
that inherits from ``LogicalRecord`` base class. While this might be non-intuitive,
it is consistent with the standard; an Explicitly Formatted Logical Record in the standard is a table
as described above, with additional metadata.

Theoretically, multiple ``EFLRSet`` instances of the same type (e.g. multiple ``ChannelSet`` instances)
can be defined in a logical file. The key requirement is that their names - ``set_name`` - are different.
There cannot be two ``ChannelSet``\ s (or two instances of another ``EFLRSet`` subclass) with the same ``set_name``.
However, usually only a single instance of each ``EFLRSet`` is defined, and the default ``set_name`` is ``None``.

The items of all ``EFLRSet`` instances of one type share a single name space in the DLIS file. A reference to an item
names its type, name, origin reference, and copy number, but not the set it belongs to. The ``copy_number`` of an
``EFLRItem`` is therefore counted over all ``EFLRSet`` instances of that type in the logical file, not only over
its own set. Two items of the same type and name in different sets then still have different copy numbers,
and references to them stay unambiguous.

In the current implementation, there is usually no need to explicitly define ``EFLRSet`` (subclass) instances
or to interact with these. User is supposed to interact with the relevant ``EFLRItem`` subclass instead,
e.g. ``ChannelItem``, created through ``add_channel`` method of ``DLISFile`` instance.
