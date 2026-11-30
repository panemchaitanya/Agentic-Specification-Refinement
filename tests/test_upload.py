"""Tests for the PRD upload decoder used by the Streamlit UI."""
import json

from specpipe.upload import (MAX_UPLOAD_BYTES, decode_prd_upload,
                            decode_spec_upload)


def test_plain_text_is_decoded_and_newlines_normalised():
    text, err = decode_prd_upload(b"Users can sign up.\r\nThey can check out.\r\n", "prd.txt")
    assert err is None
    assert text == "Users can sign up.\nThey can check out."


def test_utf8_bom_is_stripped():
    text, err = decode_prd_upload("\ufeffCaf\u00e9 app".encode("utf-8"), "prd.md")
    assert err is None and text == "Caf\u00e9 app"


def test_empty_and_whitespace_only_rejected():
    for data in (b"", b"  \n\t "):
        text, err = decode_prd_upload(data)
        assert text is None and "empty" in err


def test_oversized_rejected():
    text, err = decode_prd_upload(b"a" * (MAX_UPLOAD_BYTES + 1))
    assert text is None and "larger than" in err


def test_binary_and_non_utf8_rejected():
    text, err = decode_prd_upload(b"%PDF-1.7\x00\x01binary")
    assert text is None and "binary" in err
    text, err = decode_prd_upload("caf\u00e9".encode("latin-1"))
    assert text is None and "UTF-8" in err


SPEC_JSON = json.dumps({
    "title": "Shopping app - Specification",
    "requirements": [
        {"id": "FR-1", "kind": "FR", "text": "Users can sign up.",
         "trace_kind": "prd_sentence", "trace_ref": "Users can sign up.",
         "user_confirmed": True},
        {"id": "NFR-SEC-1", "kind": "security", "text": "OPEN: encryption?",
         "trace_kind": "human_answer", "trace_ref": "q1",
         "user_confirmed": False},
    ],
}).encode()


def test_spec_upload_round_trip():
    spec, err = decode_spec_upload(SPEC_JSON, "shopping-app.spec.json")
    assert err is None
    assert spec.title == "Shopping app - Specification"
    assert [r.id for r in spec.requirements] == ["FR-1", "NFR-SEC-1"]
    assert spec.requirements[1].user_confirmed is False
    # The rebuilt spec serialises back to the same shape.
    assert spec.to_dict()["requirements"][0]["text"] == "Users can sign up."


def test_spec_upload_ignores_unknown_keys():
    data = json.dumps({"title": "T", "generator": "future-tool", "requirements": [
        {"id": "FR-1", "kind": "FR", "text": "x", "trace_kind": "prd_sentence",
         "trace_ref": "q", "future_field": 1}]}).encode()
    spec, err = decode_spec_upload(data)
    assert err is None and len(spec.requirements) == 1


def test_spec_upload_rejects_empty_and_oversized():
    for data in (b"", b"  "):
        spec, err = decode_spec_upload(data)
        assert spec is None and "empty" in err
    spec, err = decode_spec_upload(b"a" * (MAX_UPLOAD_BYTES + 1))
    assert spec is None and "larger than" in err


def test_spec_upload_rejects_non_json():
    spec, err = decode_spec_upload(b"not json at all")
    assert spec is None and "not valid JSON" in err


def test_spec_upload_rejects_wrong_shape():
    spec, err = decode_spec_upload(b"[1, 2, 3]")
    assert spec is None and "not a ReqHQ spec" in err
    spec, err = decode_spec_upload(json.dumps({"requirements": []}).encode())
    assert spec is None and "no title" in err
    spec, err = decode_spec_upload(json.dumps({"title": "T"}).encode())
    assert spec is None and "no requirements list" in err
    spec, err = decode_spec_upload(json.dumps(
        {"title": "T", "requirements": [{"id": 1}]}).encode())
    assert spec is None and "missing fields" in err
    spec, err = decode_spec_upload(json.dumps(
        {"title": "T", "requirements": [
            {"id": "FR-1", "kind": "FR", "text": "x",
             "trace_kind": "prd_sentence", "trace_ref": "q",
             "user_confirmed": "yes"}]}).encode())
    assert spec is None and "user_confirmed" in err


def test_spec_upload_schema_versions():
    base = {"title": "T", "requirements": []}
    # Files saved before schema_version existed still load (version 1).
    spec, err = decode_spec_upload(json.dumps(base).encode())
    assert err is None and spec.title == "T"
    # Current exports carry the version and round-trip.
    from specpipe.schemas import SPEC_SCHEMA_VERSION, Spec
    assert Spec(title="T").to_dict()["schema_version"] == SPEC_SCHEMA_VERSION
    spec, err = decode_spec_upload(json.dumps(
        Spec(title="T").to_dict()).encode())
    assert err is None
    # Newer or invalid versions are refused with a clear message.
    spec, err = decode_spec_upload(json.dumps(
        {**base, "schema_version": SPEC_SCHEMA_VERSION + 1}).encode())
    assert spec is None and "newer version" in err
    spec, err = decode_spec_upload(json.dumps(
        {**base, "schema_version": "two"}).encode())
    assert spec is None and "invalid schema_version" in err
