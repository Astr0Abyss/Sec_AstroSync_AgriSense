# Nginx production proxy

`sec-agrisense.conf` terminates the existing Let's Encrypt certificate,
redirects HTTP to HTTPS, preserves forwarding/request-ID headers, and proxies
only to `127.0.0.1:3001`.

SSE uses HTTP/1.1 with proxy buffering and caching disabled, an explicit
`X-Accel-Buffering: no` response header, and 180-second send/read timeouts.
