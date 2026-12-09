"""Operator-side HTTPS reachability check. Editorial re-verification stays manual."""

import http.client
import ipaddress
import socket
from urllib.parse import urljoin, urlsplit
from app.knowledge.ingest import approved_url


def verify(url):
    for _ in range(4):
        if not approved_url(url):
            raise ValueError("Unapproved destination or redirect")
        parsed = urlsplit(url)
        answers = socket.getaddrinfo(parsed.hostname, 443, type=socket.SOCK_STREAM)
        addresses = [answer[4][0] for answer in answers]
        if not addresses or any(
            not ipaddress.ip_address(ip).is_global for ip in addresses
        ):
            raise ValueError("Non-public address")
        connection = http.client.HTTPSConnection(parsed.hostname, timeout=5)
        # TLS still verifies the publisher's hostname. Connect to the checked IP.
        connection._create_connection = lambda addr, timeout, source: (
            socket.create_connection((addresses[0], 443), timeout, source)
        )
        try:
            path = parsed.path or "/"
            connection.request(
                "HEAD", path + ("?" + parsed.query if parsed.query else "")
            )
            response = connection.getresponse()
            if response.status in (301, 302, 303, 307, 308):
                target = response.getheader("Location")
                if not target:
                    raise ValueError("Missing redirect location")
                url = urljoin(url, target)
                continue
            return response.status
        finally:
            connection.close()
    raise ValueError("Too many redirects")
