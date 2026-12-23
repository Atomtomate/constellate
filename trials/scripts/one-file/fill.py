import sys
from constellate.db import SessionLocal
from constellate.domain.vocab import ItemKind
from constellate.models import Item, ItemRef
from constellate.models.note import Note
with SessionLocal() as s:
    for i in range(int(sys.argv[1])):
        it = Item(service="youtube", kind=ItemKind.VIDEO, title=f"Video {i}", detail={})
        s.add(it); s.flush()
        s.add(ItemRef(item_id=it.id, namespace="youtube:video", value=f"v{i}"))
        s.add(Note(item_id=it.id, body=f"What I thought about video {i}. " * 12, rating=7 if i == 5 else 1 + i % 5))
    s.commit()
