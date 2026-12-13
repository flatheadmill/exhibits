# Hello, world!

The first publication exercise, 13 December 2026. The question is why a
request for the same path can yield a different document. The opening lines
are an abbreviated HTTP request, not a live packet capture. In particular,
they omit connection setup, TLS and the proxy chain. The two sites really do
have different roots, each with its own `/index.html` and `/assets/style.css`.

Open the catalogue, follow its invitation, then follow the link in the
question back. Compare the address bar, page title and the two stylesheets.
For a redirect check, visit
`https://hello.exhibits.k8s.orb.local/assets?probe=1#here`. The path should
gain a trailing slash while HTTPS, the query and the browser-held fragment
survive. The final directory has no index: a 403 instead of a directory
listing is intentional.

This checks publication, not the Tantivy simulation or its deep link.
