"""Dedup + evidence-preserving merge."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def test_new_prospect_created(fresh_db):
    from app.dedup import upsert_prospect
    pid, created = upsert_prospect("Acme Foods Ltd", official_site="https://acmefoods.example")
    assert created is True
    pid2, created2 = upsert_prospect("Acme Foods Ltd", official_site="https://www.acmefoods.example/page")
    assert created2 is False
    assert pid == pid2


def test_merge_keeps_existing_values(fresh_db):
    from app.db import db_conn
    from app.dedup import upsert_prospect
    pid, _ = upsert_prospect("Beta Ltd", description="Original", public_email="a@beta.example",
                             official_site="https://beta.example")
    pid2, created = upsert_prospect("Beta Ltd", description="", public_email="new@beta.example",
                                    official_site="https://beta.example", public_phone="+234801")
    assert pid == pid2 and created is False
    with db_conn() as conn:
        row = conn.execute("SELECT * FROM prospects WHERE id=?", (pid,)).fetchone()
    assert row["description"] == "Original"          # not overwritten
    assert row["public_email"] == "a@beta.example"    # not overwritten
    assert row["public_phone"] == "+234801"           # filled


def test_evidence_and_provenance_preserved(fresh_db):
    from app.db import db_conn
    from app.dedup import add_evidence, add_provenance, upsert_prospect
    pid, _ = upsert_prospect("Gamma Ltd", official_site="https://gamma.example")
    ev = add_evidence(pid, "https://gamma.example", "web", "Gamma", "desc", 200, "hash1", "raw")
    add_provenance(pid, "public_email", "x@gamma.example", "observed", "https://gamma.example", ev)
    pid2, _ = upsert_prospect("Gamma Ltd", official_site="https://gamma.example")
    assert pid == pid2
    with db_conn() as conn:
        evs = conn.execute("SELECT COUNT(*) c FROM evidence WHERE prospect_id=?", (pid,)).fetchone()["c"]
        provs = conn.execute("SELECT COUNT(*) c FROM field_provenance WHERE prospect_id=?", (pid,)).fetchone()["c"]
    assert evs == 1 and provs == 1


def test_name_variants_do_not_false_match(fresh_db):
    from app.dedup import find_existing
    from app.dedup import upsert_prospect
    upsert_prospect("Delta Logistics", official_site="https://delta.example")
    assert find_existing("Delta Solutions", "https://delta-solutions.example") is None
