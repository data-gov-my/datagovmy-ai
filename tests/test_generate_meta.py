import io

import httpx
import pandas as pd
import pytest
from pydantic import ValidationError

import generate_meta
from schema import MAX_FIELD_CHARS, GenerateMetaRequest
from utils import dataset_links
from utils.dataset_links import fetch_dataset

LINK = "https://storage.data.gov.my/a/b.csv"


@pytest.mark.parametrize("key", ["link_csv", "link_parquet"])
@pytest.mark.parametrize(
    "link",
    [
        "http://storage.data.gov.my/a.csv",
        "https://example.com/a.csv",
        "https://storage.data.gov.my.example.com/a.csv",
        "https://storage.data.gov.my@example.com/a.csv",
        "https://example.com\\@storage.data.gov.my/a.csv",
        "https://storage.data.gov.my:8000/a.csv",
        "https://127.0.0.1/a.csv",
        "file:///a.csv",
        "local:///a.csv",
        "simplecache::https://storage.data.gov.my/a.csv",
        "/a.csv",
        ["https://storage.data.gov.my/a.csv"],
    ],
)
def test_other_links_are_rejected(key, link):
    with pytest.raises(ValidationError):
        GenerateMetaRequest(input_data={key: link})


@pytest.mark.parametrize(
    "input_data",
    [
        {},
        {"link_csv": "", "link_parquet": None},
        {"link_csv": LINK},
        {"link_parquet": "https://storage.dosm.gov.my/a.parquet"},
    ],
)
def test_dataset_links_are_accepted(input_data):
    assert GenerateMetaRequest(input_data=input_data).input_data == input_data


def test_fetch_returns_content():
    transport = httpx.MockTransport(lambda _: httpx.Response(200, content=b"a\n1\n"))
    assert fetch_dataset(LINK, transport).read() == b"a\n1\n"


def test_fetch_does_not_follow_redirects():
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(302, headers={"Location": "https://example.com/"})

    with pytest.raises(httpx.HTTPStatusError):
        fetch_dataset(LINK, httpx.MockTransport(handler))
    assert len(requests) == 1


def test_large_files_are_skipped(monkeypatch):
    monkeypatch.setattr(dataset_links, "MAX_BYTES", 3)
    transport = httpx.MockTransport(lambda _: httpx.Response(200, content=b"a\n1\n"))
    assert fetch_dataset(LINK, transport) is None
    monkeypatch.setattr(generate_meta, "fetch_dataset", lambda _: None)
    assert generate_meta.read_sample_rows({"link_csv": LINK}) == ""


@pytest.mark.parametrize("kind", ["csv", "parquet"])
def test_sample_rows(kind, monkeypatch):
    buffer = io.BytesIO()
    getattr(pd.DataFrame({"state": ["Perlis"]}), f"to_{kind}")(buffer, index=False)
    buffer.seek(0)
    monkeypatch.setattr(generate_meta, "fetch_dataset", lambda _: buffer)
    assert "Perlis" in generate_meta.read_sample_rows({f"link_{kind}": LINK})


@pytest.mark.parametrize("key, limit", MAX_FIELD_CHARS.items())
def test_long_fields_are_rejected(key, limit):
    GenerateMetaRequest(input_data={key: "a" * limit})
    with pytest.raises(ValidationError):
        GenerateMetaRequest(input_data={key: "a" * (limit + 1)})
    with pytest.raises(ValidationError):
        GenerateMetaRequest(input_data={key: ["a" * limit]})


@pytest.mark.parametrize("kind", ["csv", "parquet"])
def test_only_first_rows_are_read(kind):
    buffer = io.BytesIO()
    getattr(pd.DataFrame({"n": range(5000)}), f"to_{kind}")(buffer, index=False)
    buffer.seek(0)
    df = getattr(generate_meta, f"read_{kind}_head")(buffer)
    assert len(df) == generate_meta.MAX_ROWS_READ


def test_empty_parquet():
    buffer = io.BytesIO()
    pd.DataFrame({"n": []}).to_parquet(buffer)
    buffer.seek(0)
    assert generate_meta.read_parquet_head(buffer).empty
