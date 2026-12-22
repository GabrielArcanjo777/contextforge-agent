from __future__ import annotations

import urllib.parse
import urllib.request


def _origin(url: str) -> tuple:
    parts = urllib.parse.urlsplit(url)
    return parts.scheme, parts.hostname, parts.port


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    """O urllib repete o Authorization em todo redirecionamento; para outro host a chave não vai junto."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and _origin(new.full_url) != _origin(req.full_url):
            new.remove_header("Authorization")
        return new


def open_url(request: urllib.request.Request, timeout: int):
    return urllib.request.build_opener(_SafeRedirect).open(request, timeout=timeout)
