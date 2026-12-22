from io import BytesIO
from typing import Optional
from urllib.parse import urlsplit

import httpx

ALLOWED_HOSTS = {"storage.data.gov.my", "storage.dosm.gov.my"}
MAX_BYTES = 50 * 1024 * 1024
TIMEOUT_SECONDS = 20


def check_dataset_link(url: object) -> str:
    """Return the URL if it is an HTTPS link to a dataset host"""
    if not isinstance(url, str):
        raise ValueError("dataset link must be a string")
    parts = urlsplit(url)
    if (
        parts.scheme != "https"
        or parts.netloc.lower() not in ALLOWED_HOSTS
        or "\\" in url
    ):
        raise ValueError("dataset link must be on an allowed host")
    return url


def fetch_dataset(
    url: str, transport: Optional[httpx.BaseTransport] = None
) -> Optional[BytesIO]:
    """Download a dataset file, or None if it is over MAX_BYTES"""
    check_dataset_link(url)
    content = BytesIO()
    with httpx.Client(
        follow_redirects=False, timeout=TIMEOUT_SECONDS, transport=transport
    ) as client:
        with client.stream("GET", url) as response:
            response.raise_for_status()
            for chunk in response.iter_bytes():
                if content.tell() + len(chunk) > MAX_BYTES:
                    return None
                content.write(chunk)
    content.seek(0)
    return content
