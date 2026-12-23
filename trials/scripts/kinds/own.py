import sqlite3
src=open('/tmp/t/own.sql').read()
for rule in ('ON DELETE RESTRICT',''):
    c=sqlite3.connect(':memory:');c.execute('PRAGMA foreign_keys=ON');c.executescript(src.replace('RULE',rule))
    for q in ("DELETE FROM detail WHERE id='from'","DELETE FROM entry WHERE id='a'","INSERT INTO detail VALUES('bad',null,null,'n',1)"):
        try: c.execute(q);r='done'
        except Exception as e: r=str(e)
        print('sqlite',rule or 'NO ACTION','|',q,'->',r)
    print([*c.execute('select * from entry_detail')])
