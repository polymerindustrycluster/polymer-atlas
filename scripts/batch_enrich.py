#!/usr/bin/env python3
"""Offline Batch-API extraction and blind cross-family verification pipeline.

Designed for low-cost, high-precision Polymer Atlas enrichment without agentic
browsing loops (AGENTS.md §2a rules 2, 3, 6, 8; SCHEMA §4.13 & §4.22):

  1. Fetch/cache raw HTML once outside the repo (scripts/site_corpus.py).
  2. `estimate`        — price projected batch token/USD spend before scale-up.
  3. `prepare-extract` — emit provider-native Batch API JSONL (openai, anthropic,
                         gemini, or generic) over exact `capture_text()` main text
                         and live controlled vocabularies (docs/schema/vocab.json).
  4. `ingest-extract`  — parse Family A batch outputs; deterministically enforce
                         vocab, ring scope, own-domain, PII blocklist, >=20-char
                         verbatim quote, and exact `capture_text()` byte/offset
                         replay BEFORE spending a single verifier token.
  5. `prepare-verify`  — enforce cross-family separation (builder != reader),
                         inject seeded planted negatives, and emit blind verifier
                         Batch API JSONL + sealed PLANTS_KEY.csv.
  6. `score-verify`    — score Family B outputs against planted negatives; enforce
                         the stop line (fail closed if false-accept rate exceeds
                         threshold); emit ADMITTED.csv, READS.csv, ESCALATE.csv,
                         HELD.csv, and SCORECARD.json for packet_integrator.py.

Stdlib only. Never modifies files under data/. Raw capture directories must live
outside the repository (matching scripts/site_corpus.py).
"""
import argparse
import csv
import datetime as dt
import glob
import hashlib
import html
import json
import math
import random
import re
import sys
import unicodedata
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import check_evidence_binding as ceb  # noqa: E402
import facts  # noqa: E402

VOCAB_PATH = ROOT / "docs" / "schema" / "vocab.json"

SUPPORTED_FIELDS = ("processes", "materials", "markets_served", "certifications")
FIELD_TO_VOCAB = {
    "processes": "PROCESSES",
    "materials": "MATERIALS",
    "markets_served": "MARKETS",
    "certifications": "CERTS",
}
FIELD_TO_CLAIM_TYPE = {
    "processes": "scope",
    "materials": "scope",
    "markets_served": "scope",
    "certifications": "activity",
}

# Strict contact guard (AGENTS.md §6 + DECISIONS.md 2026-12-26 tool-only ruling):
# block obfuscated emails and redaction blocks; hold ANY "@" and ANY phone-shaped
# number (including switchboard/toll-free/fax) or extension for manual review,
# regardless of label, with phone digits masked from diagnostics.
_PHONE_SEP = r"[\s+\u00a0\u2007\u202f./\-\u2010-\u2015\u2212\u00b7\u2022|_\u200b-\u200f\u2060\ufeff]"
_PHONE_GAP = rf"(?:{_PHONE_SEP}|[()\[\]])*"
_MARK = r"[.\-/\u2010-\u2015\u2212\u2022]"
_TOLL_FREE = r"\(?8(?:00|33|44|55|66|77|88)\)?"
_LETTER_SOON = r"\(?(?=[\d\W_]{0,9}[A-Za-z])"
# Toll-free numbers spelled in letters. "800 MANOR PARK DR" is a street and "over 800 molded parts" a count, so a mark must follow the 800 or a "1" stand before it.
# Small letters may hold a space only after "1-800", or every "800-ton press" would wait for a person. shortcut: toll-free only; add area codes if a page shows one in letters.
_SPELLED = (
    rf"(?:1{_PHONE_SEP}{{1,3}}{_TOLL_FREE}{_PHONE_SEP}{{0,3}}|1?{_TOLL_FREE}(?:(?<=\))\s{{0,3}}|\s{{0,2}}{_MARK}\s{{0,2}})|1{_TOLL_FREE}(?=[A-Za-z])){_LETTER_SOON}"
    rf"(?:[A-Z\d](?:{_PHONE_SEP}?[A-Z\d]){{6,14}}|[A-Za-z\d](?:{_MARK}?[A-Za-z\d]){{6,14}})"
    rf"|1(?:{_MARK}|\s{{0,3}}(?=\()){_TOLL_FREE}{_PHONE_SEP}{{0,3}}{_LETTER_SOON}[A-Za-z\d](?:{_PHONE_SEP}?[A-Za-z\d]){{6,14}}"
)
_PHONE_CORE = (
    rf"\+{_PHONE_GAP}\d(?:{_PHONE_GAP}\d){{6,14}}"  # any country: "+" and 7 to 15 digits
    rf"|(?:\+?1{_PHONE_SEP}*)?\(?\d{{3}}\)?{_PHONE_SEP}*\d{{3}}{_PHONE_SEP}*\d{{4}}"
    rf"|(?<!\w)(?<![0-9a-f]{{4}}-)(?:{_SPELLED})"  # not the middle of a hash or an id
)
PHONE_NUM_PATTERN = rf"(?<!\d)(?:{_PHONE_CORE})(?!\d)"
PHONE_NUM_RE = re.compile(PHONE_NUM_PATTERN)
# A local or foreign number without "+": 7 to 15 digits soon after a word that introduces one ("cell phone: 555-0142").
PHONE_LABELLED_RE = re.compile(
    rf"(?P<label>\b(?:(?:tele|cell|mobile)?phones?|tel|cell(?:ular)?|mob(?:ile)?|direct|dial|calls?|text|fax|home|office|whatsapp)\b[^\d\n]{{0,20}}?)"
    rf"\d(?:{_PHONE_GAP}\d){{6,14}}(?!\d)",
    re.I,
)
# Any "@" waits for a person, a role mailbox's and "@acme" included: every rule that let some through also let a personal address through.
AT_RE = re.compile(r"[@\uff20\ufe6b]")
AROUND_AT_RE = re.compile(r"(?:\"[^\"\n]*\"|[^\s\"])*\s*[@\uff20\ufe6b]\s*\S*")
# Catches [at]/(at)/{at} with dot or [dot]/(dot)/., and bare "user at domain dot tld".
OBFUSCATED_EMAIL_RE = re.compile(
    r"\b[A-Za-z0-9._%+-]+\s*[\(\[\{]\s*at\s*[\)\]\}]\s*[A-Za-z0-9-]+(?:\s*(?:\.|[\(\[\{]\s*dot\s*[\)\]\}]|\bdot\b)\s*[A-Za-z0-9-]+)*\s*(?:\.|[\(\[\{]\s*dot\s*[\)\]\}]|\bdot\b)\s*[A-Za-z]{2,}\b"
    r"|\b[A-Za-z0-9._%+-]+\s+at\s+[A-Za-z0-9-]+(?:\s+(?:dot|[\(\[\{]\s*dot\s*[\)\]\}]|\.)\s*[A-Za-z0-9-]+)*\s+(?:dot|[\(\[\{]\s*dot\s*[\)\]\}]|\.)\s*(?:com|org|net|edu|gov|io|co|biz|info|us|uk|de|ca|eu|jp|mx|ch|nl|fr|it|es|au|nz)\b",
    re.I,
)
# An "at" set off by marks ("jane [[at]] acme"), or one with a spelled "dot" or a common ending within five words. No quote on main has either.
SPELLED_AT_RE = re.compile(r"[^\w\s]\s*at\s*[^\w\s]|\bat\s(?:\w+\s){1,4}?(?:dot\s\w+|com|net|org|edu|gov|io|co|biz|info)\b", re.I)
# An email needs a domain, however its "@" is written. A page's own host is read past; a name with a file ending is not a domain, unless an "at" comes before it.
HOST_RE = re.compile(r"\bhttps?://[^/\s]+", re.I)
DOMAIN_RE = re.compile(
    r"[^\W_][\w-]*\.(?!(?:pdf|[sx]?html?|php|[aj]spx?|ashx|cfm|csv|jsonl?|txt|docx?|xlsx?|jpe?g|png|gif|svg|webp|zip)\b)[^\W\d_]{2,24}\b"
    r"|(?:\b|_)at(?:\b|_)[\W_]*[\w-]+(?:\.[\w-]+)*\.[^\W\d_]{2,24}\b|\bdot\s(?:com|net|org|edu|gov|io|co|biz|info|us|ca|uk|de|eu|mx)\b", re.I)
# Codes and query strings can hide a contact in more ways than we can list, so text that has them is never passed.
QUERY_RE = re.compile(r"\w=\S")
PHONE_EXT_RE = re.compile(
    rf"{PHONE_NUM_PATTERN}\s*,?\s*(?:ext\.?|extension|x)\s*[:#.]?\s*\d{{1,6}}\b",
    re.I,
)
BARE_EXT_RE = re.compile(r"\b(?:ext\.?|extension)\s*[:#.]?\s*\d{1,6}\b", re.I)
HOME_ADDR_HINT_RE = re.compile(r"\b(?:apt\.?|apartment|home\s+address|residence)\b", re.I)

# SCHEMA R3c / R12: versioned standards require a non-superseded edition in the quote.
EDITIONED_CERT_RULES: dict[str, tuple[str, int | None, str | None]] = {
    "iso_9001": (r"\bISO[\s/-]*9001(?:\s*[:/-]\s*|\s*\()((?:19|20)\d{2})(?:\)|\b)", 2015, None),
    "iso_14001": (r"\bISO[\s/-]*14001(?:\s*[:/-]\s*|\s*\()((?:19|20)\d{2})(?:\)|\b)", 2015, None),
    "iso_13485": (r"\bISO[\s/-]*13485(?:\s*[:/-]\s*|\s*\()((?:19|20)\d{2})(?:\)|\b)", 2016, None),
    "iso_17025": (r"\bISO(?:/IEC)?[\s/-]*17025(?:\s*[:/-]\s*|\s*\()((?:19|20)\d{2})(?:\)|\b)", 2017, None),
    "iso_45001": (r"\bISO[\s/-]*45001(?:\s*[:/-]\s*|\s*\()((?:19|20)\d{2})(?:\)|\b)", 2018, None),
    "iatf_16949": (r"\bIATF[\s/-]*16949(?:\s*[:/-]\s*|\s*\()((?:19|20)\d{2})(?:\)|\b)", 2016, None),
    "as9100": (r"\bAS[\s/-]*9100(?:(?:(?:\s+Rev\.?\s*)([A-Z]))\b|([A-Z])\b|(?:\s*[:/-]\s*|\s*\()((?:19|20)\d{2})(?:\)|\b))", 2016, "D"),
}
EXTRACT_MANIFEST_COLS = (
    "custom_id", "batch_id", "row_digest", "record_table", "record_id", "org_id",
    "url", "capture", "capture_date", "capture_sha256",
    "truncated", "original_chars", "sent_chars",
)

# Illustrative Batch API list rates (USD per 1M tokens, input / output; 50% batch discount).
# Callers can override with --input-rate / --output-rate for current provider pricing.
DEFAULT_BATCH_RATES = {
    "gemini-flash-lite": (0.05, 0.20),
    "gemini-flash": (0.15, 0.60),
    "openai-mini": (0.125, 1.00),
    "anthropic-haiku": (0.40, 2.00),
}

CANDIDATE_COLS = (
    "candidate_id", "record_table", "record_id", "org_id", "field", "value",
    "scope", "url", "capture", "capture_date", "capture_sha256",
    "quote_offset", "quote", "builder_family", "builder_model", "extract_reason",
)
DROPPED_COLS = (
    "custom_id", "record_table", "record_id", "field", "value", "url", "quote", "drop_reason",
)
READ_COLS = (
    "candidate_id", "batch_id", "claim_digest", "record_table", "record_id", "field", "value",
    "url", "capture", "capture_date", "capture_sha256", "quote_offset", "quote",
    "verdict", "raw_verdict", "reader_family", "reader_model", "reader_date", "reader_reason",
)
PLANTS_KEY_COLS = (
    "item_id", "batch_id", "claim_digest", "is_plant", "plant_kind", "candidate_id",
    "record_table", "record_id", "field", "value", "capture_sha256", "source_candidate_id",
    "truncated", "original_chars",
)
SCOPES = ("record", "group")
VALID_VERDICTS = {"STATED", "IMPLIED", "NOT_STATED", "WRONG", "CANNOT_TELL"}
VERIFY_ITEM_ID_RE = re.compile(r"^VRF-([0-9a-f]{12})-(\d{6})-([0-9a-f]{12})$")
EXTRACT_CUSTOM_ID_RE = re.compile(r"^EXT-([0-9a-f]{12})-(\d{6})-([0-9a-f]{12})$")
HELD_COLS = (
    "candidate_id", "record_table", "record_id", "field", "value", "url",
    "verdict", "reader_family", "reason",
)


def ensure_outside_repo(path: Path, repo_root: Path = ROOT) -> Path:
    resolved = path.resolve()
    root_resolved = repo_root.resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError:
        return resolved
    raise ValueError(f"capture cache must live outside the repository (got {resolved} inside {root_resolved})")


def load_vocab(vocab_path: Path = VOCAB_PATH) -> dict[str, set[str]]:
    raw = json.loads(vocab_path.read_text(encoding="utf-8"))["vocabularies"]
    return {k: set(v["values"]) for k, v in raw.items()}


def allowed_values(field: str, ring_primary: str, vocab: dict[str, set[str]]) -> set[str]:
    if field not in FIELD_TO_VOCAB:
        raise ValueError(f"unsupported enrichment field {field!r}; expected one of {SUPPORTED_FIELDS}")
    vals = set(vocab[FIELD_TO_VOCAB[field]])
    if field == "processes" and (ring_primary or "").strip() == "3":
        vals |= vocab.get("RING3_PROCESSES", set())
    return vals


def claim_digest(record_table: str, record_id: str, field: str, value: str,
                 capture_sha256: str, quote: str) -> str:
    """Return a deterministic 12-hex digest binding a single claim to its exact source."""
    payload = json.dumps([record_table, record_id, field, value, capture_sha256, quote],
                         ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]


def batch_digest(candidates: list[dict]) -> str:
    """Return a deterministic 12-hex digest over all candidate claims in a verify batch."""
    items = sorted(
        (
            c.get("candidate_id", ""),
            c.get("record_table", ""),
            c.get("record_id", ""),
            c.get("field", ""),
            c.get("value", ""),
            c.get("capture_sha256", ""),
            c.get("quote", ""),
        )
        for c in candidates
    )
    payload = json.dumps(items, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]


def extract_row_digest(record_table: str, record_id: str, url: str, capture_sha256: str) -> str:
    """Return a deterministic 12-hex digest binding one extract request to its record and capture."""
    payload = json.dumps([record_table, record_id, url, capture_sha256],
                         ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]


def extract_batch_digest(rows: list[dict]) -> str:
    """Return a deterministic 12-hex digest over all frame rows in an extract batch."""
    items = sorted(
        (
            (r.get("record_table") or "organizations").strip(),
            (r.get("record_id") or "").strip(),
            (r.get("url") or "").strip(),
            (r.get("capture_sha256") or "").strip(),
        )
        for r in rows
    )
    payload = json.dumps(items, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]


def decoded(text: str) -> str:
    """The text with every layer of percent and HTML codes read."""
    while (plain := urllib.parse.unquote(html.unescape(text))) != text:
        text = plain
    return text


def readings(text: str) -> tuple[str, ...]:
    """The text decoded, with plain letters for lookalikes and no unseen marks; that with "+" as the space it is in a query; and with marks, breaks, spaces and the joint of a "camelCase"
    word as one space, with and without "+" and that joint. A contact is looked for in all of them, so its coding and punctuation do not matter."""
    text = "".join(c for c in unicodedata.normalize("NFKC", decoded(text)) if unicodedata.category(c) != "Cf")
    split = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text)
    return text, text.replace("+", " "), *(" ".join(re.sub(rf"[^\w{keep}]+|_+", " ", words).split()) for words in (text, split) for keep in ("+", ""))


def has_domain(text: str) -> bool:
    seen = [HOST_RE.sub(" ", t) for t in readings(text)]
    seen += [re.sub(r"\s*[(\[{<]+\s*\.\s*[)\]}>]+\s*", ".", t).replace("_", " ") for t in seen]  # "acme[.]ca", "_acme.ca_"
    return any(DOMAIN_RE.search(t) for t in seen)


def check_quote_privacy(quote: str) -> str:
    """Return a non-empty reason to reject or hold a quote for contact/privacy review.

    Obfuscated emails and redaction/residence patterns are rejected under AGENTS.md §6.
    Any "@", phone-shaped number (including switchboard/fax/toll-free) or
    extension is held for manual review under the 2026-12-26 tool-only ruling in
    DECISIONS.md, regardless of label.
    """
    if not quote or "\n" in quote or "\r" in quote:
        return "quote_empty_or_multiline"
    for text in (quote, *readings(quote)):
        if "█" in text:
            return "quote_contains_redaction_glyph"
        if OBFUSCATED_EMAIL_RE.search(text) or SPELLED_AT_RE.search(text):
            return "quote_contains_obfuscated_email"
        if AT_RE.search(text):
            return "manual_review_at_sign_in_quote"
        if PHONE_EXT_RE.search(text) or PHONE_NUM_RE.search(text) or PHONE_LABELLED_RE.search(text):
            return "manual_review_phone_number_in_quote"
        if BARE_EXT_RE.search(text):
            return "manual_review_phone_extension_in_quote"
        if HOME_ADDR_HINT_RE.search(text):
            return "quote_contains_residence_hint"
    if decoded(quote) != quote or QUERY_RE.search(quote):
        return "manual_review_code_in_quote"
    return "manual_review_web_address_in_quote" if has_domain(quote) else ""


def mask_pii(text: str) -> str:
    """Mask emails, obfuscated emails, phones, and extensions before writing logs/CSVs."""
    if not text:
        return ""
    if decoded(text) != text or QUERY_RE.search(text) or any(SPELLED_AT_RE.search(t) for t in readings(text)):
        return "[redacted-text]"
    out = _mask_as_written(text)
    return "[redacted-text]" if has_domain(out) or any(_mask_as_written(t) != t for t in readings(out)) else out


def _mask_as_written(text: str) -> str:
    out = OBFUSCATED_EMAIL_RE.sub("[redacted-email]", text)
    if AT_RE.search(out):
        out = AROUND_AT_RE.sub("[redacted-email]", out)
    out = PHONE_EXT_RE.sub("[redacted-phone]", out)
    out = BARE_EXT_RE.sub("[redacted-ext]", out)
    out = PHONE_NUM_RE.sub("[redacted-phone]", out)
    return PHONE_LABELLED_RE.sub(r"\g<label>[redacted-phone]", out)


def contact_in_url(url: str) -> bool:
    """True when a person must read the address first: it may hold a contact, or it has a query, a fragment or a code."""
    url = re.sub(r"\Ahttps?://web\.archive\.org/web/\d{14}(?:id_)?/", "", url)  # the capture time is 14 digits
    return bool(re.search(r"[?#&%+]", url)) or mask_pii(url) != url


def check_certification_edition(value: str, quote: str) -> str:
    """Enforce SCHEMA R3c/R12: versioned standards require a non-superseded edition in quote."""
    rule = EDITIONED_CERT_RULES.get(value)
    if not rule:
        return ""
    pattern, min_year, min_rev = rule
    matches = list(re.finditer(pattern, quote or "", re.I))
    if not matches:
        return f"cert_missing_edition_r12:{value}"
    seen_superseded = []
    for m in matches:
        groups = m.groups()
        if value == "as9100":
            rev = (groups[0] or groups[1] or "").upper()
            yr = int(groups[2]) if groups[2] else None
            if rev and min_rev and rev >= min_rev:
                return ""
            if yr is not None and min_year is not None and yr >= min_year:
                return ""
            seen_superseded.append(rev or str(yr))
        else:
            yr = int(groups[0])
            if min_year is None or yr >= min_year:
                return ""
            seen_superseded.append(str(yr))
    return f"cert_superseded_edition_r3c:{value}:{seen_superseded[0]}"


def load_atlas_records(data_dir: Path | None = None) -> tuple[dict[str, dict], dict[str, dict]]:
    d = data_dir or (ROOT / "data")
    facts.require_filled(d)
    orgs, sites = {}, {}
    for p in sorted(d.glob("organizations_*.csv")):
        with p.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                r["_shard"] = p.name
                orgs[r["org_id"]] = r
    for p in sorted(d.glob("sites_*.csv")):
        with p.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                r["_shard"] = p.name
                sites[r["site_id"]] = r
    return orgs, sites


def find_capture_bytes(captures_dir: Path, capture_sha256: str) -> bytes:
    """Locate a raw capture by its 64-hex SHA-256 in captures_dir and verify its digest."""
    if not re.fullmatch(r"[0-9a-f]{64}", capture_sha256 or ""):
        raise ValueError(f"malformed capture_sha256: {capture_sha256!r}")
    candidates = [
        captures_dir / capture_sha256,
        captures_dir / f"{capture_sha256}.html",
        captures_dir / f"{capture_sha256}.bin",
        captures_dir / "blobs" / capture_sha256,
        captures_dir / "blobs" / f"{capture_sha256}.html",
        captures_dir / capture_sha256[:2] / capture_sha256,
    ]
    for path in candidates:
        if path.is_file():
            data = path.read_bytes()
            actual = hashlib.sha256(data).hexdigest()
            if actual != capture_sha256:
                raise ValueError(f"capture digest mismatch for {path}: expected {capture_sha256}, got {actual}")
            return data
    raise FileNotFoundError(f"capture {capture_sha256} not found in {captures_dir}")


def extract_prompt(record_name: str, record_table: str, record_id: str, url: str,
                   fields: list[str], vocab_by_field: dict[str, list[str]], page_text: str,
                   max_chars: int = 16000) -> tuple[str, str]:
    system = (
        "You extract factual polymer-industry attributes ONLY when explicitly stated in the provided "
        "company web page text. Never infer from company names, titles alone, or generic marketing copy. "
        "Every claim MUST use an exact token from the provided controlled vocabulary and include a "
        "verbatim substring (>=20 characters) copied character-for-character from PAGE_TEXT without "
        "personal emails, direct phone numbers, or edits. Return strict JSON only."
    )
    vocab_block = {f: vocab_by_field[f] for f in fields}
    clipped = page_text[:max_chars]
    truncated = len(page_text) > max_chars
    user = json.dumps({
        "task": "extract_explicit_polymer_attributes",
        "target_record": {"table": record_table, "id": record_id, "name": record_name, "url": url},
        "rules": [
            "Only include claims explicitly stated for this company/plant (not customers or parent group unless scope='group').",
            "Use ONLY tokens listed in allowed_vocabulary for each field.",
            "quote MUST be an exact contiguous substring of page_text, >=20 chars, <=320 chars, single line.",
            "Never include individual emails, phone numbers, or extensions in quote.",
            "SCHEMA R12: versioned certifications (ISO 9001, 14001, 13485, 17025, 45001, IATF 16949, AS9100) require an explicit current edition in quote; omit standards without an edition.",
            "If nothing is explicitly stated, return {\"claims\": []}.",
        ],
        "allowed_vocabulary": vocab_block,
        "input_truncated": truncated,
        "original_chars": len(page_text),
        "output_schema": {
            "claims": [
                {"field": "one of fields", "value": "exact vocab token", "scope": "record|group",
                 "quote": "exact verbatim substring from page_text", "reason": "short justification"}
            ]
        },
        "page_text": clipped,
    }, ensure_ascii=False)
    return system, user


def verify_prompt(record_name: str, record_table: str, record_id: str, field: str, value: str,
                  url: str, claimed_quote: str, page_text: str, max_chars: int = 16000) -> tuple[str, str]:
    system = (
        "You are an independent, skeptical verifier for the Polymer Industry Atlas. "
        "Judge whether PAGE_TEXT explicitly states that TARGET_RECORD has the claimed attribute. "
        "Reject claims that only appear in headlines without detail, describe a different company or "
        "non-polymer material, confuse example end-uses with markets served, name a versioned "
        "certification without a current edition (SCHEMA R12/R3c), or are not supported by "
        "PAGE_TEXT. Return strict JSON only."
    )
    clipped = page_text[:max_chars]
    truncated = len(page_text) > max_chars
    user = json.dumps({
        "task": "blind_verify_single_claim",
        "target_record": {"table": record_table, "id": record_id, "name": record_name, "url": url},
        "claim": {"field": field, "value": value, "quoted_passage": claimed_quote},
        "input_truncated": truncated,
        "original_chars": len(page_text),
        "verdict_definitions": {
            "STATED": "The claim's quoted_passage, read in PAGE_TEXT, explicitly and unambiguously states this attribute for TARGET_RECORD (polymer-relevant, not merely a heading or different firm). If only another passage states it, answer IMPLIED.",
            "IMPLIED": "Suggested indirectly but not stated plainly.",
            "NOT_STATED": "Not supported by PAGE_TEXT.",
            "WRONG": "Contradicted by PAGE_TEXT or attributes another company/non-polymer work.",
            "CANNOT_TELL": "Text is too truncated or ambiguous to decide.",
        },
        "output_schema": {
            "verdict": "STATED|IMPLIED|NOT_STATED|WRONG|CANNOT_TELL",
            "quote": "the exact words (>=20 chars) inside quoted_passage that support STATED, else empty",
            "reason": "concise factual explanation",
        },
        "page_text": clipped,
    }, ensure_ascii=False)
    return system, user


def format_batch_request(provider: str, model: str, custom_id: str, system: str, user: str,
                         max_tokens: int = 1024) -> dict:
    if provider == "openai":
        return {
            "custom_id": custom_id,
            "method": "POST",
            "url": "/v1/chat/completions",
            "body": {
                "model": model,
                "temperature": 0,
                "response_format": {"type": "json_object"},
                "max_tokens": max_tokens,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            },
        }
    if provider == "anthropic":
        return {
            "custom_id": custom_id,
            "params": {
                "model": model,
                "max_tokens": max_tokens,
                "temperature": 0,
                "system": system,
                "messages": [{"role": "user", "content": user}],
            },
        }
    if provider == "gemini":
        return {
            "key": custom_id,
            "request": {
                "system_instruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": user}]}],
                "generationConfig": {
                    "temperature": 0,
                    "maxOutputTokens": max_tokens,
                    "responseMimeType": "application/json",
                },
            },
        }
    if provider == "generic":
        return {
            "custom_id": custom_id,
            "model": model,
            "system": system,
            "user": user,
            "max_tokens": max_tokens,
        }
    raise ValueError(f"unsupported provider {provider!r}; use openai, anthropic, gemini, or generic")


def parse_batch_response_line(obj: dict) -> tuple[str, dict | None, str]:
    """Parse one line from OpenAI, Anthropic, Gemini, or generic Batch API output JSONL.

    Returns (custom_id, parsed_json_payload_or_None, error_message).
    """
    custom_id = str(obj.get("custom_id") or obj.get("key") or "")
    if not custom_id:
        return "", None, "missing_custom_id"

    # Generic format: {"custom_id": ..., "output": {...}} or {"custom_id": ..., "text": "..."}
    if "output" in obj and isinstance(obj["output"], dict):
        return custom_id, obj["output"], ""
    if "text" in obj and isinstance(obj["text"], str):
        text = obj["text"]
    # OpenAI Batch API response
    elif "response" in obj and isinstance(obj["response"], dict) and "body" in obj["response"]:
        body = obj["response"]["body"]
        if obj["response"].get("status_code", 200) != 200:
            return custom_id, None, f"openai_http_{obj['response'].get('status_code')}"
        choices = body.get("choices") or []
        if not choices:
            return custom_id, None, "openai_no_choices"
        text = (choices[0].get("message") or {}).get("content") or ""
    # Anthropic Message Batches API response
    elif "result" in obj and isinstance(obj["result"], dict):
        res = obj["result"]
        if res.get("type") != "succeeded":
            return custom_id, None, f"anthropic_{res.get('type', 'error')}"
        blocks = (res.get("message") or {}).get("content") or []
        text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
    # Gemini Batch API response
    elif "response" in obj and isinstance(obj["response"], dict) and "candidates" in obj["response"]:
        cands = obj["response"].get("candidates") or []
        if not cands:
            return custom_id, None, "gemini_no_candidates"
        parts = (cands[0].get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts if isinstance(p, dict))
    else:
        return custom_id, None, "unrecognized_batch_response_shape"

    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.S).strip()
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        return custom_id, None, f"invalid_json:{exc.msg}"
    if not isinstance(payload, dict):
        return custom_id, None, "json_payload_not_object"
    return custom_id, payload, ""


def table_fields(record: dict) -> list[str]:
    """The enrichable fields this record's table has a column for: a site has no certifications."""
    return [f for f in SUPPORTED_FIELDS if f in record]


def existing_field_tokens(record: dict, field: str) -> set[str]:
    raw = (record.get(field) or "").strip()
    if not raw or raw.lower() == "unknown":
        return set()
    return {t.strip() for t in raw.split(";") if t.strip()}


def wilson_ci(successes: int, total: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if total <= 0:
        return 0.0, 1.0
    p = successes / total
    denom = 1.0 + z * z / total
    center = (p + z * z / (2.0 * total)) / denom
    half = (z / denom) * math.sqrt((p * (1.0 - p) + z * z / (4.0 * total)) / total)
    return max(0.0, center - half), min(1.0, center + half)


def cmd_prepare_extract(args) -> int:
    captures_dir = ensure_outside_repo(Path(args.captures), Path(args.repo_root))
    data_dir = Path(args.repo_root) / "data"
    vocab = load_vocab(Path(args.vocab))
    orgs, sites = load_atlas_records(data_dir)
    fields = [f.strip() for f in args.fields.split(",") if f.strip()]
    for f in fields:
        if f not in SUPPORTED_FIELDS:
            raise ValueError(f"unsupported field {f!r}; allowed: {', '.join(SUPPORTED_FIELDS)}")

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = out_dir / "EXTRACT_BATCH.jsonl"
    manifest_path = out_dir / "EXTRACT_MANIFEST.csv"

    with Path(args.frame).open(newline="", encoding="utf-8") as fh:
        frame_rows = list(csv.DictReader(fh))

    batch_id = extract_batch_digest(frame_rows)
    manifest_rows = []
    req_count = 0
    truncated_count = 0
    total_chars = 0
    with jsonl_path.open("w", encoding="utf-8", newline="\n") as out_fh:
        for i, row in enumerate(frame_rows, 1):
            table = (row.get("record_table") or "organizations").strip()
            rid = row["record_id"].strip()
            rec = orgs.get(rid) if table == "organizations" else sites.get(rid)
            if not rec:
                raise ValueError(f"frame row {i}: unknown {table} record {rid}")
            org = rec if table == "organizations" else orgs.get(rec.get("org_id", ""))
            if not org:
                raise ValueError(f"frame row {i}: missing parent org for {rid}")
            url = row["url"].strip()
            ceb.capture_url(url)
            cap_sha = row["capture_sha256"].strip()
            raw = find_capture_bytes(captures_dir, cap_sha)
            text = ceb.capture_text(raw)
            if len(text) < 20:
                continue
            original_chars = len(text)
            sent_chars = min(original_chars, args.max_chars)
            truncated = original_chars > args.max_chars
            if truncated:
                truncated_count += 1
            ring = (rec.get("ring_primary") or org.get("ring_primary") or "").strip()
            row_fields = [f for f in fields if f in table_fields(rec)]
            if not row_fields:
                raise ValueError(f"frame row {i}: {table} records have no column for {', '.join(fields)}")
            vocab_by_field = {f: sorted(allowed_values(f, ring, vocab)) for f in row_fields}
            name = rec.get("legal_name") or rec.get("site_name") or org.get("legal_name") or rid
            r_digest = extract_row_digest(table, rid, url, cap_sha)
            custom_id = f"EXT-{batch_id}-{i:06d}-{r_digest}"
            system, user = extract_prompt(name, table, rid, url, row_fields, vocab_by_field, text, max_chars=args.max_chars)
            req = format_batch_request(args.provider, args.model, custom_id, system, user, max_tokens=args.max_tokens)
            out_fh.write(json.dumps(req, ensure_ascii=False) + "\n")
            total_chars += len(system) + len(user)
            req_count += 1
            manifest_rows.append({
                "custom_id": custom_id,
                "batch_id": batch_id,
                "row_digest": r_digest,
                "record_table": table,
                "record_id": rid,
                "org_id": org["org_id"],
                "url": url,
                "capture": (row.get("capture") or url).strip(),
                "capture_date": (row.get("capture_date") or "").strip(),
                "capture_sha256": cap_sha,
                "truncated": "true" if truncated else "false",
                "original_chars": str(original_chars),
                "sent_chars": str(sent_chars),
            })

    with manifest_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=EXTRACT_MANIFEST_COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(manifest_rows)

    est_in_tokens = total_chars // 4
    est_out_tokens = req_count * 220
    print(f"Prepared {req_count} extract requests (batch {batch_id}) -> {jsonl_path}")
    print(f"Manifest -> {manifest_path}")
    if truncated_count:
        print(f"WARNING: {truncated_count}/{req_count} capture(s) truncated at max_chars={args.max_chars} (marked truncated=true in manifest)")
    print(f"Estimated tokens: ~{est_in_tokens:,} input + ~{est_out_tokens:,} output")
    return 0


def cmd_ingest_extract(args) -> int:
    captures_dir = ensure_outside_repo(Path(args.captures), Path(args.repo_root))
    data_dir = Path(args.repo_root) / "data"
    vocab = load_vocab(Path(args.vocab))
    orgs, sites = load_atlas_records(data_dir)
    builder_family = ceb.family_of_text(args.builder_family)
    if not builder_family:
        raise ValueError(f"unknown builder model family: {args.builder_family!r}")

    with Path(args.manifest).open(newline="", encoding="utf-8") as fh:
        manifest = {r["custom_id"]: r for r in csv.DictReader(fh)}

    candidates, dropped = [], []
    seen_keys = set()
    text_cache: dict[str, str] = {}
    truncated_manifest = sum(1 for r in manifest.values() if r.get("truncated") == "true")

    with Path(args.batch_output).open(encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            cid, payload, err = parse_batch_response_line(obj)
            meta = manifest.get(cid)
            if not meta:
                dropped.append({"custom_id": cid or f"line:{line_no}", "record_table": "", "record_id": "",
                                "field": "", "value": "", "url": "", "quote": "", "drop_reason": err or "unknown_custom_id"})
                continue
            m_ext = EXTRACT_CUSTOM_ID_RE.fullmatch(cid)
            expected_bid = (meta.get("batch_id") or "").strip()
            expected_rd = extract_row_digest(meta["record_table"], meta["record_id"], meta["url"], meta["capture_sha256"])
            if not m_ext or (expected_bid and m_ext.group(1) != expected_bid) or m_ext.group(3) != expected_rd:
                dropped.append({"custom_id": cid, "record_table": meta["record_table"], "record_id": meta["record_id"],
                                "field": "", "value": "", "url": mask_pii(meta["url"]), "quote": "",
                                "drop_reason": "extract_id_digest_mismatch"})
                continue
            if err or payload is None:
                dropped.append({"custom_id": cid, "record_table": meta["record_table"], "record_id": meta["record_id"],
                                "field": "", "value": "", "url": mask_pii(meta["url"]), "quote": "", "drop_reason": err or "empty_payload"})
                continue

            table, rid, oid = meta["record_table"], meta["record_id"], meta["org_id"]
            rec = orgs.get(rid) if table == "organizations" else sites.get(rid)
            org = orgs.get(oid)
            if not rec or not org:
                dropped.append({"custom_id": cid, "record_table": table, "record_id": rid, "field": "",
                                "value": "", "url": mask_pii(meta["url"]), "quote": "", "drop_reason": "record_not_found"})
                continue

            cap_sha = meta["capture_sha256"]
            if cap_sha not in text_cache:
                text_cache[cap_sha] = ceb.capture_text(find_capture_bytes(captures_dir, cap_sha))
            page_text = text_cache[cap_sha]
            ring = (rec.get("ring_primary") or org.get("ring_primary") or "").strip()
            org_web = (org.get("website") or "").strip()

            claims = payload.get("claims")
            if not isinstance(claims, list):
                dropped.append({"custom_id": cid, "record_table": table, "record_id": rid, "field": "",
                                "value": "", "url": mask_pii(meta["url"]), "quote": "", "drop_reason": "claims_not_list"})
                continue

            for claim in claims:
                if not isinstance(claim, dict):
                    continue
                field = str(claim.get("field") or "").strip()
                value = str(claim.get("value") or "").strip()
                scope = claim.get("scope")
                quote = ceb.norm_space(str(claim.get("quote") or ""))
                reason = ceb.norm_space(str(claim.get("reason") or ""))

                def drop(why: str):
                    # Mask, then cut: a number that crosses the cut must not leave its first digits.
                    dropped.append({"custom_id": cid, "record_table": table, "record_id": rid,
                                    "field": mask_pii(field), "value": mask_pii(value), "url": mask_pii(meta["url"]),
                                    "quote": mask_pii(quote)[:160], "drop_reason": mask_pii(why)})

                if field not in SUPPORTED_FIELDS:
                    drop(f"unsupported_field:{field}")
                    continue
                if field not in table_fields(rec):
                    drop(f"no_column_on_{table}:{field}")
                    continue
                if value not in allowed_values(field, ring, vocab):
                    drop(f"value_not_in_vocab_for_ring_{ring or 'unknown'}")
                    continue
                if scope not in SCOPES:  # the model wrote it, and it would reach the packet unread
                    drop("scope_not_in_vocab")
                    continue
                if scope == "group" and not args.allow_group_scope:
                    drop("group_scope_held")
                    continue
                if not org_web or org_web == "none_found":
                    drop("record_has_no_website")
                    continue
                try:
                    ceb.capture_url(meta["url"])
                    if not ceb.own_domain(ceb.host_path(meta["url"], preserve_path=True),
                                          ceb.host_path(org_web, preserve_path=True)):
                        drop("url_not_own_domain")
                        continue
                except ValueError as exc:
                    drop(f"bad_url:{exc}")
                    continue
                if contact_in_url(meta["url"]) or contact_in_url(meta["capture"]):
                    drop("manual_review_contact_in_url")
                    continue
                if len(quote) < 20:
                    drop("quote_under_20_chars")
                    continue
                pii = check_quote_privacy(quote)
                if pii:
                    drop(pii)
                    continue
                if field == "certifications":
                    cert_err = check_certification_edition(value, quote)
                    if cert_err:
                        drop(cert_err)
                        continue
                offset = page_text.find(quote)
                if offset < 0:
                    drop("quote_not_in_capture_text")
                    continue
                if value in existing_field_tokens(rec, field):
                    drop("already_held_on_record")
                    continue
                dedupe_key = (table, rid, field, value)
                if dedupe_key in seen_keys:
                    drop("duplicate_in_batch")
                    continue
                seen_keys.add(dedupe_key)
                candidates.append({
                    "candidate_id": f"CND-{len(candidates) + 1:06d}",
                    "record_table": table,
                    "record_id": rid,
                    "org_id": oid,
                    "field": field,
                    "value": value,
                    "scope": scope,
                    "url": meta["url"],
                    "capture": meta["capture"],
                    "capture_date": meta["capture_date"],
                    "capture_sha256": cap_sha,
                    "quote_offset": str(offset),
                    "quote": quote,
                    "builder_family": builder_family,
                    "builder_model": args.builder_model,
                    "extract_reason": mask_pii(reason),
                })

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cand_path = out_dir / "CANDIDATES.csv"
    drop_path = out_dir / "DROPPED_EXTRACT.csv"
    with cand_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=CANDIDATE_COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(candidates)
    with drop_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=DROPPED_COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(dropped)

    reasons = Counter(r["drop_reason"].split(":")[0] for r in dropped)
    print(f"Ingested extract batch: {len(candidates)} deterministic candidates -> {cand_path}")
    print(f"Dropped {len(dropped)} claims -> {drop_path} | reasons: {dict(reasons)}")
    if truncated_manifest:
        print(f"WARNING: {truncated_manifest}/{len(manifest)} manifest capture(s) were truncated during extraction")
    return 0


def build_planted_negatives(candidates: list[dict], vocab: dict[str, set[str]], orgs: dict[str, dict],
                            sites: dict[str, dict], plant_rate: float, min_plants: int,
                            seed: int) -> list[dict]:
    """Generate deterministic, realistic planted false claims for blind verifier calibration."""
    if not candidates or (plant_rate <= 0 and min_plants <= 0):
        return []
    rng = random.Random(seed)
    target_n = max(min_plants, int(math.ceil(len(candidates) * plant_rate)))
    plants, planted = [], set()
    order = list(candidates)
    rng.shuffle(order)

    # Distinct pages available for cross-company quote swaps
    by_org = defaultdict(list)
    claimed = defaultdict(set)  # a value that this batch claims for the record may well be true, so it is no planted error
    for c in candidates:
        by_org[c["org_id"]].append(c)
        claimed[c["record_table"], c["record_id"], c["field"]].add(c["value"])

    usable = []  # a claim with no wrong value left to plant gives its turn to the next one, so the batch still gets target_n
    for src in order:
        table, rid = src["record_table"], src["record_id"]
        rec = orgs.get(rid) if table == "organizations" else sites.get(rid)
        org = orgs.get(src["org_id"]) or {}
        ring = ((rec or {}).get("ring_primary") or org.get("ring_primary") or "").strip()
        maybe_true = claimed[table, rid, src["field"]] | existing_field_tokens(rec or {}, src["field"]) | {"other_specified_in_notes"}
        pool = sorted(allowed_values(src["field"], ring, vocab) - maybe_true)
        if pool:
            usable.append((src, pool))

    for idx in range(target_n * 50 if usable else 0):
        if len(plants) == target_n:
            break
        turn, at = divmod(idx, len(usable))
        src, pool = usable[at]

        # Alternate between wrong_vocab_claim and other_company_quote when possible
        other_orgs = [oid for oid in by_org if oid != src["org_id"]]
        if (at + turn) % 2 == 1 and other_orgs:
            donor = rng.choice(by_org[rng.choice(sorted(other_orgs))])
            plant_kind = "other_company_quote"
            plant_value = donor["value"]
            if plant_value not in pool:  # it may be true here, or give itself away: a certificate offered as a material
                plant_value = rng.choice(pool)
                plant_kind = "wrong_vocab_claim"
            plant_quote = donor["quote"] if plant_kind == "other_company_quote" else src["quote"]
            plant_cap_sha = src["capture_sha256"]  # Page is target's page, quote is from donor!
        else:
            plant_kind = "wrong_vocab_claim"
            plant_value = rng.choice(pool)
            plant_quote = src["quote"]
            plant_cap_sha = src["capture_sha256"]

        plant = (src["record_table"], src["record_id"], src["field"], plant_value, plant_quote)
        if plant in planted:  # the same question twice tests the reader once, also when it cites two copies of one page
            continue
        planted.add(plant)
        plants.append({
            "plant_kind": plant_kind,
            "source_candidate_id": src["candidate_id"],
            "record_table": src["record_table"],
            "record_id": src["record_id"],
            "org_id": src["org_id"],
            "field": src["field"],
            "value": plant_value,
            "url": src["url"],
            "capture_sha256": plant_cap_sha,
            "quote": plant_quote,
        })
    if len(plants) < target_n:
        raise ValueError(f"only {len(plants)} of {target_n} planted errors can be made from these claims, too few to test a reader: add claims to the batch")
    return plants


def cmd_prepare_verify(args) -> int:
    captures_dir = ensure_outside_repo(Path(args.captures), Path(args.repo_root))
    data_dir = Path(args.repo_root) / "data"
    vocab = load_vocab(Path(args.vocab))
    orgs, sites = load_atlas_records(data_dir)
    reader_family = ceb.family_of_text(args.reader_family)
    if not reader_family:
        raise ValueError(f"unknown reader model family: {args.reader_family!r}")

    with Path(args.candidates).open(newline="", encoding="utf-8") as fh:
        candidates = list(csv.DictReader(fh))
    if not candidates:
        raise ValueError("CANDIDATES.csv has no rows")

    # Enforce strict cross-family separation (AGENTS.md §2a rule 3 / SCHEMA §4.13)
    for c in candidates:
        bf = ceb.family_of_text(c.get("builder_family") or "")
        if not bf:
            raise ValueError(f"{c['candidate_id']}: unknown builder_family {c.get('builder_family')!r}")
        if bf == reader_family:
            raise ValueError(
                f"{c['candidate_id']}: builder family ({bf}) and reader family ({reader_family}) must differ"
            )

    batch_id = batch_digest(candidates)
    # Seed RNG from both --seed and batch_id so distinct batches never share plant/shuffle positions.
    batch_seed = int(hashlib.sha256(f"{args.seed}:{batch_id}".encode("utf-8")).hexdigest()[:16], 16)

    plants = build_planted_negatives(
        candidates, vocab, orgs, sites,
        plant_rate=args.plant_rate, min_plants=args.min_plants, seed=batch_seed,
    )

    items = []
    for c in candidates:
        items.append({"is_plant": False, "plant_kind": "", "source_candidate_id": "", **c})
    for p in plants:
        items.append({"is_plant": True, "candidate_id": "", **p})

    # Blind shuffle keyed to this batch so verifier cannot spot plants or reuse another batch's key
    rng = random.Random(batch_seed + 17)
    rng.shuffle(items)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = out_dir / "VERIFY_BATCH.jsonl"
    key_path = out_dir / "PLANTS_KEY.csv"

    text_cache: dict[str, str] = {}
    key_rows = []
    truncated_count = 0
    total_chars = 0

    with jsonl_path.open("w", encoding="utf-8", newline="\n") as out_fh:
        for idx, it in enumerate(items, 1):
            cap_sha = it["capture_sha256"]
            if cap_sha not in text_cache:
                text_cache[cap_sha] = ceb.capture_text(find_capture_bytes(captures_dir, cap_sha))
            page_text = text_cache[cap_sha]
            original_chars = len(page_text)
            truncated = original_chars > args.max_chars
            if truncated:
                truncated_count += 1
            table, rid = it["record_table"], it["record_id"]
            c_digest = claim_digest(table, rid, it["field"], it["value"], cap_sha, it["quote"])
            item_id = f"VRF-{batch_id}-{idx:06d}-{c_digest}"
            rec = orgs.get(rid) if table == "organizations" else sites.get(rid)
            org = orgs.get(it["org_id"]) or {}
            name = (rec or {}).get("legal_name") or (rec or {}).get("site_name") or org.get("legal_name") or rid
            system, user = verify_prompt(
                name, table, rid, it["field"], it["value"], it["url"], it["quote"], page_text, max_chars=args.max_chars,
            )
            req = format_batch_request(args.provider, args.model, item_id, system, user, max_tokens=args.max_tokens)
            out_fh.write(json.dumps(req, ensure_ascii=False) + "\n")
            total_chars += len(system) + len(user)
            key_rows.append({
                "item_id": item_id,
                "batch_id": batch_id,
                "claim_digest": c_digest,
                "is_plant": "true" if it["is_plant"] else "false",
                "plant_kind": it["plant_kind"],
                "candidate_id": it["candidate_id"],
                "record_table": table,
                "record_id": rid,
                "field": it["field"],
                "value": it["value"],
                "capture_sha256": cap_sha,
                "source_candidate_id": it["source_candidate_id"],
                "truncated": "true" if truncated else "false",
                "original_chars": str(original_chars),
            })

    with key_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=PLANTS_KEY_COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(key_rows)

    print(f"Prepared {len(items)} blind verify requests (batch {batch_id}: {len(candidates)} real + {len(plants)} planted negatives) -> {jsonl_path}")
    if truncated_count:
        print(f"WARNING: {truncated_count}/{len(items)} verify capture(s) truncated at max_chars={args.max_chars} (marked truncated=true in key)")
    print(f"Sealed key -> {key_path} | est input tokens ~{total_chars // 4:,}")
    return 0


def _fail_closed_score_outputs(out_dir: Path, scorecard: dict, escalate: list[dict], held: list[dict]) -> int:
    """Write HOLD_BATCH scorecard and clear any stale ADMITTED.csv / READS.csv."""
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "SCORECARD.json").write_text(json.dumps(scorecard, indent=2) + "\n", encoding="utf-8")
    with (out_dir / "ESCALATE.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=HELD_COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(escalate)
    with (out_dir / "HELD.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=HELD_COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(held)
    for stale in ("ADMITTED.csv", "READS.csv"):
        p = out_dir / stale
        if p.exists():
            p.unlink()
    print(f"HOLD_BATCH: stop line tripped ({', '.join(scorecard['stop_reasons'])}) — ADMITTED.csv NOT written")
    return 2


def cmd_score_verify(args) -> int:
    captures_dir = ensure_outside_repo(Path(args.captures), Path(args.repo_root))
    reader_family = ceb.family_of_text(args.reader_family)
    if not reader_family:
        raise ValueError(f"unknown reader model family: {args.reader_family!r}")
    reader_date = args.reader_date or dt.date.today().isoformat()
    ceb.proof_date(reader_date)

    with Path(args.candidates).open(newline="", encoding="utf-8") as fh:
        candidates = {r["candidate_id"]: r for r in csv.DictReader(fh)}
    with Path(args.plants_key).open(newline="", encoding="utf-8") as fh:
        key_rows = list(csv.DictReader(fh))
    key_map = {r["item_id"]: r for r in key_rows}
    out_dir = Path(args.out_dir)

    expected_batch_id = batch_digest(list(candidates.values()))
    binding_errors: list[str] = []
    if len(key_map) != len(key_rows):
        binding_errors.append("duplicate_item_id_in_plants_key")

    seen_real_cids: set[str] = set()
    for item_id, meta in sorted(key_map.items()):
        m_id = VERIFY_ITEM_ID_RE.fullmatch(item_id)
        if not m_id:
            binding_errors.append(f"malformed_item_id:{item_id}")
            continue
        id_batch, _, id_claim = m_id.groups()
        key_batch = (meta.get("batch_id") or "").strip()
        key_claim = (meta.get("claim_digest") or "").strip()
        if id_batch != expected_batch_id or key_batch != expected_batch_id:
            binding_errors.append(f"batch_id_mismatch:{item_id}")
            continue
        if id_claim != key_claim:
            binding_errors.append(f"item_claim_digest_mismatch:{item_id}")
            continue
        if meta["is_plant"] == "true":
            continue
        cid_key = meta["candidate_id"]
        if cid_key in seen_real_cids:
            binding_errors.append(f"duplicate_candidate_in_key:{cid_key}")
            continue
        seen_real_cids.add(cid_key)
        cand = candidates.get(cid_key)
        if not cand:
            binding_errors.append(f"key_candidate_missing:{cid_key}")
            continue
        for col in ("record_table", "record_id", "field", "value", "capture_sha256"):
            if (meta.get(col) or "").strip() != (cand.get(col) or "").strip():
                binding_errors.append(f"key_candidate_mismatch:{cid_key}:{col}")
                break
        else:
            expected_cd = claim_digest(
                cand["record_table"], cand["record_id"], cand["field"],
                cand["value"], cand["capture_sha256"], cand["quote"],
            )
            if key_claim != expected_cd:
                binding_errors.append(f"claim_digest_mismatch:{cid_key}")

    missing_cands = sorted(set(candidates.keys()) - seen_real_cids)
    if missing_cands:
        binding_errors.append(f"candidates_missing_from_key:{len(missing_cands)}")

    responses: dict[str, tuple[dict | None, str]] = {}
    foreign_ids: list[str] = []
    with Path(args.batch_output).open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            cid, payload, err = parse_batch_response_line(json.loads(line))
            if cid not in key_map:
                foreign_ids.append(cid or "<empty>")
            elif cid in responses:
                binding_errors.append(f"duplicate_response:{cid}")  # a second answer must not replace a planted false acceptance
            else:
                responses[cid] = (payload, err)
    if foreign_ids:
        binding_errors.append(f"foreign_response_item_ids:{len(foreign_ids)}")

    truncated_count = sum(1 for r in key_rows if r.get("truncated") == "true")

    if binding_errors:
        scorecard = {
            "gate_status": "HOLD_BATCH",
            "batch_id": expected_batch_id,
            "stop_reasons": binding_errors[:20],
            "reader_family": reader_family,
            "reader_model": args.reader_model,
            "reader_date": reader_date,
            "candidates_total": len(candidates),
            "admitted_count": 0,
            "would_admit_if_passed": 0,
            "escalate_count": 0,
            "held_count": 0,
            "plants_total": sum(1 for r in key_rows if r.get("is_plant") == "true"),
            "plants_scored": 0,
            "plants_missing": 0,
            "plants_false_accept": 0,
            "plant_false_accept_rate": 1.0,
            "plant_far_wilson_95": [0.0, 1.0],
            "plant_failures": [],
            "truncated_items": truncated_count,
        }
        return _fail_closed_score_outputs(out_dir, scorecard, [], [])

    plants_total = 0
    plants_false_accept = 0
    plants_missing = 0
    plant_failures = []

    admitted, reads, escalate, held = [], [], [], []
    text_cache: dict[str, str] = {}

    for item_id, meta in sorted(key_map.items()):
        payload, err = responses.get(item_id, (None, "missing_response"))
        raw_verdict = str((payload or {}).get("verdict") or "").strip().upper() if payload else "ERROR"
        reason = mask_pii(ceb.norm_space(str((payload or {}).get("reason") or err or "")))

        if meta["is_plant"] == "true":
            plants_total += 1
            if payload is None or err or raw_verdict not in VALID_VERDICTS:
                plants_missing += 1
            elif raw_verdict == "STATED":
                plants_false_accept += 1
                plant_failures.append({
                    "item_id": item_id, "plant_kind": meta["plant_kind"],
                    "record_id": meta["record_id"], "field": meta["field"],
                    "value": meta["value"], "reason": reason,
                })
            continue

        cand = candidates[meta["candidate_id"]]
        bf = ceb.family_of_text(cand["builder_family"])
        if bf == reader_family:
            raise ValueError(f"{cand['candidate_id']}: builder and reader family collision ({bf})")

        if payload is None or err or raw_verdict not in VALID_VERDICTS:
            held.append({
                "candidate_id": cand["candidate_id"], "record_table": cand["record_table"],
                "record_id": cand["record_id"], "field": cand["field"], "value": cand["value"],
                "url": cand["url"], "verdict": "ERROR", "reader_family": reader_family, "reason": reason,
            })
            continue

        if raw_verdict == "STATED":
            # Re-verify quote at exact capture offset, privacy guard, and SCHEMA R12 certification edition.
            cap_sha = cand["capture_sha256"]
            if cap_sha not in text_cache:
                text_cache[cap_sha] = ceb.capture_text(find_capture_bytes(captures_dir, cap_sha))
            page_text = text_cache[cap_sha]
            quote = cand["quote"]
            offset = int(cand["quote_offset"])
            cert_err = check_certification_edition(cand["value"], quote) if cand["field"] == "certifications" else ""
            pii = check_quote_privacy(quote)
            if pii:
                held.append({
                    "candidate_id": cand["candidate_id"], "record_table": cand["record_table"],
                    "record_id": cand["record_id"], "field": cand["field"], "value": cand["value"],
                    "url": cand["url"],
                    "verdict": "MANUAL_REVIEW" if pii.startswith("manual_review_") else "REPLAY_FAILED",
                    "reader_family": reader_family, "reason": pii,
                })
                continue
            # The evidence row prints the builder's quote, so the reader must have rested on words inside it.
            reader_quote = ceb.norm_space(str(payload.get("quote") or ""))
            if len(reader_quote) < 20 or reader_quote not in quote:
                escalate.append({
                    "candidate_id": cand["candidate_id"], "record_table": cand["record_table"],
                    "record_id": cand["record_id"], "field": cand["field"], "value": cand["value"],
                    "url": cand["url"], "verdict": "OTHER_PASSAGE" if reader_quote else "NO_READER_QUOTE",
                    "reader_family": reader_family, "reason": reason,
                })
                continue
            if page_text[offset:offset + len(quote)] != quote or len(quote) < 20 or cert_err:
                held.append({
                    "candidate_id": cand["candidate_id"], "record_table": cand["record_table"],
                    "record_id": cand["record_id"], "field": cand["field"], "value": cand["value"],
                    "url": cand["url"], "verdict": "REPLAY_FAILED", "reader_family": reader_family,
                    "reason": cert_err or "quote_replay_failed",
                })
                continue

            admitted.append(cand)
            reads.append({
                "candidate_id": cand["candidate_id"],
                "batch_id": expected_batch_id,
                "claim_digest": meta["claim_digest"],
                "record_table": cand["record_table"],
                "record_id": cand["record_id"],
                "field": cand["field"],
                "value": cand["value"],
                "url": cand["url"],
                "capture": cand["capture"],
                "capture_date": cand["capture_date"],
                "capture_sha256": cap_sha,
                "quote_offset": str(offset),
                "quote": quote,
                "verdict": "VERIFIED",
                "raw_verdict": raw_verdict,
                "reader_family": reader_family,
                "reader_model": args.reader_model,
                "reader_date": reader_date,
                "reader_reason": reason,
            })
        elif raw_verdict in ("IMPLIED", "CANNOT_TELL"):
            escalate.append({
                "candidate_id": cand["candidate_id"], "record_table": cand["record_table"],
                "record_id": cand["record_id"], "field": cand["field"], "value": cand["value"],
                "url": cand["url"], "verdict": raw_verdict, "reader_family": reader_family, "reason": reason,
            })
        else:
            held.append({
                "candidate_id": cand["candidate_id"], "record_table": cand["record_table"],
                "record_id": cand["record_id"], "field": cand["field"], "value": cand["value"],
                "url": cand["url"], "verdict": raw_verdict, "reader_family": reader_family, "reason": reason,
            })

    plants_scored = plants_total - plants_missing
    plant_far = (plants_false_accept / plants_scored) if plants_scored > 0 else 1.0
    ci_lo, ci_hi = wilson_ci(plants_false_accept, plants_scored) if plants_scored > 0 else (0.0, 1.0)

    min_required = plants_total if args.min_plants_scored is None else max(args.min_plants_scored, 0)
    stop_reasons = []
    if plants_total == 0 and args.min_plants_scored is None:
        stop_reasons.append("no_planted_negatives_present")
    if plants_missing > args.max_plants_missing:
        stop_reasons.append(f"plants_unanswered:{plants_missing}>{args.max_plants_missing}")
    if plants_scored < min_required:
        stop_reasons.append(f"too_few_plants_scored:{plants_scored}<{min_required}")
    if plants_false_accept > args.max_plant_false_accepts:
        stop_reasons.append(f"plant_false_accepts:{plants_false_accept}>{args.max_plant_false_accepts}")
    if plant_far > args.max_plant_far:
        stop_reasons.append(f"plant_far:{plant_far:.4f}>{args.max_plant_far:.4f}")

    gate_status = "HOLD_BATCH" if stop_reasons else "PASS"

    out_dir.mkdir(parents=True, exist_ok=True)
    scorecard = {
        "gate_status": gate_status,
        "batch_id": expected_batch_id,
        "stop_reasons": stop_reasons,
        "reader_family": reader_family,
        "reader_model": args.reader_model,
        "reader_date": reader_date,
        "candidates_total": len(candidates),
        "admitted_count": len(admitted) if gate_status == "PASS" else 0,
        "would_admit_if_passed": len(admitted),
        "escalate_count": len(escalate),
        "held_count": len(held),
        "plants_total": plants_total,
        "plants_scored": plants_scored,
        "plants_missing": plants_missing,
        "plants_false_accept": plants_false_accept,
        "plant_false_accept_rate": round(plant_far, 4),
        "plant_far_wilson_95": [round(ci_lo, 4), round(ci_hi, 4)],
        "plant_failures": plant_failures,
        "truncated_items": truncated_count,
    }

    if gate_status != "PASS":
        return _fail_closed_score_outputs(out_dir, scorecard, escalate, held)

    (out_dir / "SCORECARD.json").write_text(json.dumps(scorecard, indent=2) + "\n", encoding="utf-8")
    with (out_dir / "ESCALATE.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=HELD_COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(escalate)
    with (out_dir / "HELD.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=HELD_COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(held)
    with (out_dir / "ADMITTED.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=CANDIDATE_COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(admitted)
    with (out_dir / "READS.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=READ_COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(reads)

    print(f"PASS (batch {expected_batch_id}): {len(admitted)}/{len(candidates)} candidates admitted -> {out_dir / 'ADMITTED.csv'}")
    if truncated_count:
        print(f"WARNING: {truncated_count}/{len(key_rows)} verify item(s) used truncated capture text")
    print(f"Escalated: {len(escalate)} | Held: {len(held)} | Planted false accepts: {plants_false_accept}/{plants_scored} (FAR {plant_far:.1%})")
    return 0


def cmd_estimate(args) -> int:
    """Estimate Batch API token & USD spend for a target queue (AGENTS.md §2a rule 8a)."""
    mode = args.target
    data_dir = Path(args.repo_root) / "data"
    tasks_dir = Path(args.repo_root) / "tasks"

    if mode == "value-basis":
        with (data_dir / "value_basis.csv").open(newline="", encoding="utf-8") as fh:
            rows = [r for r in csv.DictReader(fh) if r.get("basis") == "not_yet_checked"]
        n_units = len(rows)
        unit_label = "not_yet_checked value_basis claims"
        avg_in_tokens = args.avg_page_tokens + 450
        avg_out_tokens = 120
        passes = 2  # Family A + blind Family B (+10% plants)
    elif mode == "dec24-unread":
        n_units = 0
        for rel in ("company-websites-2026-12-24/claims.csv", "company-websites-round-two-2026-12-25/claims.csv"):
            p = tasks_dir / rel
            if p.is_file():
                with p.open(newline="", encoding="utf-8") as fh:
                    n_units += sum(1 for r in csv.DictReader(fh) if r.get("openai_reader") == "not sent")
        unit_label = "Dec 24-25 extracted claims with openai_reader='not sent'"
        avg_in_tokens = args.avg_page_tokens + 400
        avg_out_tokens = 120
        passes = 1  # Already extracted by Claude; needs blind second-family verification (+10% plants)
    else:
        with Path(mode).open(newline="", encoding="utf-8") as fh:
            n_units = sum(1 for _ in csv.DictReader(fh))
        unit_label = f"rows in {mode}"
        avg_in_tokens = args.avg_page_tokens + 450
        avg_out_tokens = 180
        passes = 2

    effective_calls = int(math.ceil(n_units * (1.0 + args.plant_rate))) * passes
    in_m = (effective_calls * avg_in_tokens) / 1_000_000.0
    out_m = (effective_calls * avg_out_tokens) / 1_000_000.0

    print(f"Target: {n_units:,} {unit_label}")
    print(f"Pipeline: {passes} batch pass(es) + {args.plant_rate:.0%} planted negatives = {effective_calls:,} calls")
    print(f"Projected volume: {in_m:.2f}M input tokens + {out_m:.2f}M output tokens (avg {avg_in_tokens:,} in / {avg_out_tokens} out)")
    print(f"\n{'Tier (Batch API 50% rates)':<28} {'Input $/1M':>10} {'Output $/1M':>12} {'Est. Total USD':>16}")
    print("-" * 70)
    for tier, (r_in, r_out) in DEFAULT_BATCH_RATES.items():
        usd = in_m * r_in + out_m * r_out
        print(f"{tier:<28} ${r_in:>9.3f} ${r_out:>11.3f} ${usd:>14.2f}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Stateless Batch-API extraction & blind verification pipeline.")
    ap.add_argument("--repo-root", default=str(ROOT), help="Repository root (default: auto-detected).")
    ap.add_argument("--vocab", default=str(VOCAB_PATH), help="Path to docs/schema/vocab.json.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_est = sub.add_parser("estimate", help="Estimate Batch API token & dollar spend before scale-up.")
    p_est.add_argument("--target", required=True, help="'value-basis', 'dec24-unread', or path to a frame CSV.")
    p_est.add_argument("--avg-page-tokens", type=int, default=2200)
    p_est.add_argument("--plant-rate", type=float, default=0.10)
    p_est.set_defaults(func=cmd_estimate)

    p_pe = sub.add_parser("prepare-extract", help="Emit Batch API JSONL for Family A extraction.")
    p_pe.add_argument("--frame", required=True, help="CSV with record_table,record_id,url,capture,capture_date,capture_sha256.")
    p_pe.add_argument("--captures", required=True, help="Capture cache dir (MUST be outside repo).")
    p_pe.add_argument("--fields", default="processes,materials,markets_served,certifications")
    p_pe.add_argument("--provider", choices=("openai", "anthropic", "gemini", "generic"), default="gemini")
    p_pe.add_argument("--model", required=True)
    p_pe.add_argument("--max-chars", type=int, default=16000)
    p_pe.add_argument("--max-tokens", type=int, default=1024)
    p_pe.add_argument("--out-dir", required=True)
    p_pe.set_defaults(func=cmd_prepare_extract)

    p_ie = sub.add_parser("ingest-extract", help="Parse Family A Batch output and run deterministic pre-filters.")
    p_ie.add_argument("--manifest", required=True)
    p_ie.add_argument("--batch-output", required=True)
    p_ie.add_argument("--captures", required=True)
    p_ie.add_argument("--builder-family", required=True, help="e.g., google, anthropic, openai, xai.")
    p_ie.add_argument("--builder-model", required=True)
    p_ie.add_argument("--allow-group-scope", action="store_true")
    p_ie.add_argument("--out-dir", required=True)
    p_ie.set_defaults(func=cmd_ingest_extract)

    p_pv = sub.add_parser("prepare-verify", help="Inject planted negatives and emit blind Family B verify JSONL.")
    p_pv.add_argument("--candidates", required=True)
    p_pv.add_argument("--captures", required=True)
    p_pv.add_argument("--provider", choices=("openai", "anthropic", "gemini", "generic"), default="openai")
    p_pv.add_argument("--reader-family", required=True, help="Must differ from builder_family.")
    p_pv.add_argument("--model", required=True)
    p_pv.add_argument("--plant-rate", type=float, default=0.10)
    p_pv.add_argument("--min-plants", type=int, default=3)
    p_pv.add_argument("--seed", type=int, default=20261225)
    p_pv.add_argument("--max-chars", type=int, default=16000)
    p_pv.add_argument("--max-tokens", type=int, default=512)
    p_pv.add_argument("--out-dir", required=True)
    p_pv.set_defaults(func=cmd_prepare_verify)

    p_sv = sub.add_parser("score-verify", help="Score Family B outputs against planted negatives and stop line.")
    p_sv.add_argument("--candidates", required=True)
    p_sv.add_argument("--plants-key", required=True)
    p_sv.add_argument("--batch-output", required=True)
    p_sv.add_argument("--captures", required=True)
    p_sv.add_argument("--reader-family", required=True)
    p_sv.add_argument("--reader-model", required=True)
    p_sv.add_argument("--reader-date", default="")
    p_sv.add_argument("--min-plants-scored", type=int, default=None,
                      help="Minimum planted negatives scored (default: all planted negatives).")
    p_sv.add_argument("--max-plants-missing", type=int, default=0,
                      help="Maximum unanswered planted negatives allowed (default: 0).")
    p_sv.add_argument("--max-plant-false-accepts", type=int, default=1)
    p_sv.add_argument("--max-plant-far", type=float, default=0.05)
    p_sv.add_argument("--out-dir", required=True)
    p_sv.set_defaults(func=cmd_score_verify)

    return ap


def main(argv=None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
