"""The portal's URLs and parameter names.

The page offers its rows and pods as radio inputs whose ``name`` attributes are
the same words the server accepts as query parameters, so the two names below
serve both the URL builder here and the selector reader.
"""

from __future__ import annotations

from urllib.parse import urlencode, urlsplit

from rack_power_csv.model import PodKey

ROW_PARAM = "rownum"
POD_PARAM = "podletter"

_JSON_VIEW = (("rtype", "json"), ("alerts", "true"))


def page_url(base_url: str) -> str:
    """The portal page itself, which carries the row and pod selectors."""
    return base_url


def pod_json_url(base_url: str, pod: PodKey) -> str:
    """The JSON view of one row and pod."""
    query = urlencode([(ROW_PARAM, pod.row), (POD_PARAM, pod.pod), *_JSON_VIEW])
    return f"{base_url}?{query}"


def is_portal_page(url: str, base_url: str) -> bool:
    """Whether ``url`` is the portal page, as opposed to somewhere a login detour led."""
    there, home = urlsplit(url), urlsplit(base_url)
    return (there.scheme, there.netloc) == (home.scheme, home.netloc) and there.path.startswith(
        home.path
    )


def redacted(url: str) -> str:
    """``url`` without its query or fragment, safe to print or log."""
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}{parts.path}"
