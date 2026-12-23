"""Source-adapter interface that ``services/`` calls and ``sources/`` satisfies.

A service calls the interface; an entry point hands it the concrete adapter. The
structural protocol means neither layer imports the other: ``sources/`` does not
subclass anything from ``services/``, and ``services/`` imports no concrete adapter.

``CatalogueAdapter`` is the second protocol (``docs/03-architecture.md``): it yields catalogue
facts for the cache, not drafts.
"""

from collections.abc import Iterator, Mapping, Sequence
from typing import Any, Protocol

from constellate.domain.draft import Batch, Catalogue


class SourceAdapter(Protocol):
    """What every adapter of a log source must look like.

    A concrete adapter in ``sources/`` satisfies this protocol structurally: it has the
    right members without subclassing. Reached only from an entry point (``poll.py``, an
    importer) or a service, never from another layer or leaf.
    """

    key: str
    """The source row's key, such as ``spotify-export``."""

    service: str
    """The service every draft it produces is of."""

    def fetch(self, cursor: Mapping[str, Any] | None = None) -> Iterator[Batch]:
        """Yield batches oldest first, each with the cursor position it covers.

        A file has no cursor and ignores the argument; a poller reads only its own shape
        from it. The adapter does HTTP or file parsing and never touches the database.

        What it raises is stored on the run and shown by ``GET /sources``, and logged. The poller
        (``poll.py``) therefore shows a plain ``RuntimeError``'s text, so word one for the owner
        to read and put no secret, URL or record content in it; any other error is shown by its
        type's name only, since its text may quote a URL with its key.
        """
        ...


class CatalogueAdapter(Protocol):
    """What an adapter of a catalogue-only source must look like; its facts reach the cache only."""

    key: str
    """The source row's key, such as ``youtube-data-api``."""

    service: str
    """The service whose items it knows."""

    namespace: str
    """The item-ref namespace it can be asked about, such as ``youtube:video``."""

    def lookup(self, values: Sequence[str]) -> Iterator[Mapping[str, Catalogue | None]]:
        """Yield one mapping per request, together holding every value once.

        None is the catalogue's answer that it does not know the value; a request that got no
        answer raises instead, worded as ``SourceAdapter.fetch`` asks.
        """
        ...


def shown_error(error: Exception) -> RuntimeError:
    """Return an error in words safe to store and log, as ``SourceAdapter.fetch`` sets out.

    A new exception, because the log also prints the text of whatever an old one was raised
    from. It keeps the traceback, so the log still says which line failed.
    """
    text = str(error) if type(error) is RuntimeError else f"{type(error).__name__} (text withheld)"
    return RuntimeError(text).with_traceback(error.__traceback__)
