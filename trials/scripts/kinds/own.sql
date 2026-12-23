CREATE TABLE kind(id text primary key);
CREATE TABLE entry(id text primary key, kind_id text not null references kind(id));
CREATE TABLE detail(id text primary key, kind_id text references kind(id), entry_id text references entry(id) on delete cascade, name text not null, asked int not null default 1, CHECK ((kind_id is null) <> (entry_id is null)));
CREATE TABLE entry_detail(entry_id text references entry(id) on delete cascade, detail_id text references detail(id) RULE, value text not null, primary key(entry_id,detail_id));
INSERT INTO kind VALUES('band'); INSERT INTO entry VALUES('a','band'),('b','band');
INSERT INTO detail VALUES('from','band',null,'From',1),('own',null,'a','Met them at',1);
INSERT INTO entry_detail VALUES('a','from','x'),('a','own','y'),('b','from','z');
