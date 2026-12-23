"""How details are stored: rows against one JSON column. Invented data, SQLite in memory."""
import json, os
os.environ["CONSTELLATE_DATABASE_URL"]="sqlite://"
from sqlalchemy import create_engine,event,text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from constellate.models import Base,Detail,Kind,EntryDetail
from constellate.repos import entries as repo
from constellate.services import entries,kinds
e=create_engine("sqlite://",poolclass=StaticPool);event.listen(e,"connect",lambda c,_:c.execute("PRAGMA foreign_keys=ON"))
Base.metadata.create_all(e);s=Session(e,expire_on_commit=False)
ch=kinds.add_kind(s,"Channel");ba=kinds.add_kind(s,"Band")
r=kinds.add_detail(s,ch.id,"My rating","stars");w=kinds.add_detail(s,ch.id,"Start with","words");br=kinds.add_detail(s,ba.id,"My rating","stars")
save=lambda i,k,d:entries.save(s,i,kind_id=k.id,name="X",text="",links=["https://youtube.com/@x"],themes=[],details=d)
vals=lambda x:{v.detail.name+("" if v.detail.asked else " (away)")+"/"+("ch" if v.detail.kind_id==ch.id else "ba"):v.value for v in entries.get(s,x).values}
x=save(None,ch,{r.id:"4",w.id:"Ärger im Moor"}).id
kinds.change(s,r,name="How good");print("rename           ",vals(x))
kinds.change(s,r,name=None,asked=False);print("take away        ",vals(x))
save(x,ch,{w.id:"Neu Ärger"});print("save without it  ",vals(x))
kinds.change(s,r,name=None,asked=True);print("put back         ",vals(x))
save(x,ba,{br.id:""});print("other kind       ",vals(x))
save(x,ch,{});print("and back         ",vals(x))
try: s.delete(r);s.flush();print("DELETED")
except Exception as err: s.rollback();print("delete a detail  ",type(err).__name__)
print("search rows      ",len(repo.find(s,text="Ärger")))
# one rating for all kinds, later: point the values at one detail
save(x,ba,{br.id:"5"});s.execute(text("select 1"))
n=s.execute(text("select count(*) from entry_detail a join entry_detail b on a.entry_id=b.entry_id where a.detail_id=:a and b.detail_id=:b"),{"a":r.id.hex,"b":br.id.hex}).scalar();print("both ratings on one entry, needs a choice:",n)
# the same as one JSON column, as SQLAlchemy writes it
from sqlalchemy import Table,Column,Integer,JSON,MetaData,insert,select,String,cast
m=MetaData();j=Table("j",m,Column("id",Integer,primary_key=True),Column("d",JSON));m.create_all(e)
s.execute(insert(j).values(id=1,d={str(w.id):"Ärger im Moor"}));print("stored JSON      ",s.execute(text("select d from j")).scalar())
print("search JSON text ",len(s.execute(select(j).where(cast(j.c.d,String).icontains("Ärger"))).all()), "and for a piece of an id:",len(s.execute(select(j).where(cast(j.c.d,String).icontains(str(w.id)[:6]))).all()))
