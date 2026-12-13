# Exhibits

A demo shows what software does. An exhibit lets us examine how it could
possibly do it. The Athenaeum keeps the changing account. An exhibit can
continue to show a particular moment without tracking every later change.

One deployment serves independent sites. The [catalogue](https://exhibits.k8s.orb.local/)
introduces them; it is not their application shell. The first installation
uses [Hello, world!](https://hello.exhibits.k8s.orb.local/) to demonstrate
that the same request path selects different files on different hosts.
See [the installation notes](notes/hello/README.md).

## Add or revise an exhibit

1. Make `rooms/<slug>/index.html`. The slug is one lowercase DNS label:
   1–63 letters, numbers or internal hyphens. The site owns `/` at
   `https://<slug>.exhibits.k8s.orb.local/`. Choose its own typography,
   navigation, media and interaction. No shared UI or build tool is required.
2. Let a direct visitor discover the question, the revision or moment
   depicted, and the material omissions. Mark the corresponding text in
   the index with `data-label="question"`, `data-label="moment"` and
   `data-label="omissions"`, once each on separate elements. These
   attributes mark meanings, not mandatory headings or a visual component.
   For a labelled image, the check reads its alternative text.
3. Add one authored invitation to `catalogue/index.html` with the absolute
   HTTPS root URL including its final slash. Summarize why to enter rather
   than maintaining a second copy of the label.
4. Keep provenance, tests and any build sources in `notes/<slug>/`. Ordinary
   static files are their own source. If a room needs compilation, document
   its export and commit the resulting static files in that room. Test the
   exported work. Corrections need not advance the moment depicted.
5. Check, deploy, and inspect the rendered site at its own origin, including
   its direct links. Adding a room requires no routing edits.

**Every file in catalogue/ and rooms/ is published**, including uncommitted
files. Keep drafts out. The checker catches common debris and symlinks; it
cannot judge whether the writing is honest or the site useful. Remove stray
Finder `.DS_Store` files from these directories if reported. The check
rejects even deliberately placed Markdown, source maps, Python and shell
files; revise the policy explicitly if a visitor needs those files. Separate
origins are not a security boundary for untrusted applications. Do not use
parent-domain cookies. A backend or stronger isolation belongs elsewhere.

## Check and publish locally

From this repository root, with Python 3.9 or later:

```sh
python3 deploy/check.py
python3 -m unittest discover -s deploy
```

Publishing additionally needs Docker, kubectl, curl, OrbStack Kubernetes,
the trusted local OrbStack development CA, and the existing shared nginx
IngressClass and controller. This repository neither installs nor changes
that infrastructure. Do not switch global contexts or bypass TLS trust.

```sh
python3 deploy/orbstack.py
python3 deploy/orbstack.py --verify-only
```

The first command installs or updates. The second repeats the checks on
the local image and running publication without building or applying anything.
Both commands use explicit `orbstack` contexts, require a literal loopback
HTTPS Kubernetes API and refuse foreign resource and hostname claims.

The build copies only the public trees and the replacement NGINX site
configuration. The script tests NGINX syntax and the file inventory, applies
the separate namespace and one Deployment/ClusterIP Service, restarts an
existing Deployment to adopt the rebuilt `exhibits:local` tag, and waits for
one ready pod matching the local image ID. No registry is involved. Health
probes supply the catalogue Host; a pod-IP request with no matching virtual
host would correctly get a 404.

The direct Service check sends each intended Host to
`http://exhibits.exhibits.svc.cluster.local/` before applying the Ingress.
One exact catalogue rule and `*.exhibits.k8s.orb.local` route to the same
port 80. The wildcard covers one label, not the catalogue or deeper names.
OrbStack supplies trusted HTTPS; there is no application TLS secret or
LoadBalancer. Inside NGINX, the exact name selects `/srv/catalogue`; a
constrained label selects `/srv/rooms/<slug>`. Other hosts never fall
back to the catalogue. Responses require revalidation, and directory
redirects are relative so the browser retains HTTPS.

The script verifies the live rules and repeats byte, cache, redirect and
negative-host checks through trusted HTTPS. A failed check stops publication;
it does not roll back resources already applied or switch to another route.
Inspect the failure before rerunning. Do not replace a failed wildcard with
an explicit Hello rule: the wildcard is part of the experiment.

For intentional removal, first perform the same literal loopback API and
ownership checks. Delete only the application manifests, Ingress first:

```sh
kubectl --context orbstack --namespace exhibits delete -f deploy/ingress.yaml
kubectl --context orbstack --namespace exhibits delete -f deploy/kubernetes.yaml
```

The namespace is separate. Leave it in place unless independently reviewed
for other resources and explicitly selected for removal.
