# Security policy

## Measures in place
- Secrets only via environment variables (`.env` is git-ignored); the Gemini key is sent only in a request header to Google.
- Strict server-side validation with allow-lists, numeric ranges and length caps; 16 KB request body limit.
- Per-client token-bucket rate limiting on all API writes (HTTP 429).
- Strict Content-Security-Policy (no inline scripts or styles), `X-Frame-Options: DENY`, `nosniff`,
  `no-referrer`, COOP, HSTS over HTTPS, and `Cache-Control: no-store` on API responses.
- The UI renders untrusted text with `textContent` only. A test checks that `innerHTML` and `eval` are never used.
- Prompt-injection mitigation: user text is delimited and treated as data; answers are grounded in server-side results.
- The container runs as a non-root user.

## Reporting a vulnerability
Please open a private security advisory on the repository rather than a public issue.
