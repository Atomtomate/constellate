"""Source adapters.

One module per external source — Spotify, YouTube, a Takeout export — that translates
what the source gives into what ``domain/`` defines: a draft event, or a catalogue's facts
about an item. Each adapter is reached only through its protocol in ``services/sources.py``,
``SourceAdapter`` or ``CatalogueAdapter``; nothing in the four layers imports a module from
this package directly.
"""
