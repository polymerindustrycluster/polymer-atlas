-- One row is one value, for one record, from one source. SQLite reads this file as it is; facts_dolt.py makes Dolt's from it.
CREATE TABLE record (record_id TEXT PRIMARY KEY);
CREATE TABLE term (field TEXT NOT NULL, value TEXT NOT NULL, PRIMARY KEY (field, value));
CREATE TABLE fact (
  record_id    TEXT NOT NULL REFERENCES record (record_id),
  field        TEXT NOT NULL,
  value        TEXT NOT NULL,
  -- quoted: the source's words are here. listed: a source is named, no words kept.
  -- mentioned: an evidence row in data/ names the value. unproven: nothing names it.
  basis        TEXT NOT NULL CHECK (basis IN ('quoted', 'listed', 'mentioned', 'unproven')),
  source_class TEXT NOT NULL,
  source_ref   TEXT NOT NULL,
  quote        TEXT NOT NULL,
  archive_ref  TEXT NOT NULL,
  captured_on  TEXT NOT NULL,
  observed_on  TEXT NOT NULL,
  tier         TEXT NOT NULL CHECK (tier IN ('', 'A', 'B', 'C', 'U')),
  -- blank on a new fact: its id is made from record, field, value and source.
  evidence_id  TEXT NOT NULL,
  -- no: a source states it, and the record does not hold it.
  in_record    TEXT NOT NULL CHECK (in_record IN ('yes', 'no')),
  batch        TEXT NOT NULL CHECK (batch <> ''),
  note         TEXT NOT NULL,
  PRIMARY KEY (record_id, field, value, source_ref, evidence_id),
  FOREIGN KEY (field, value) REFERENCES term (field, value),
  CHECK ((basis = 'quoted') = (quote <> '')),
  CHECK ((basis IN ('quoted', 'listed')) = (source_ref <> '')),
  CHECK ((basis IN ('quoted', 'listed')) = (source_class <> '')),
  CHECK ((basis IN ('quoted', 'listed')) = (tier <> '')),
  CHECK ((archive_ref = '') = (captured_on = '')),
  CHECK (source_ref <> '' OR (archive_ref = '' AND observed_on = '' AND note = '')),
  CHECK (in_record = 'yes' OR source_ref <> ''),
  CHECK (basis <> 'mentioned' OR evidence_id <> ''),
  CHECK (basis <> 'unproven' OR evidence_id = '')
);
