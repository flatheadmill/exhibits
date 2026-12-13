"""Publish Exhibits to this Mac's OrbStack only, or recheck a publication."""

import argparse
import ipaddress
import json
import subprocess
import time
from email.parser import BytesHeaderParser
from urllib.parse import quote, urlsplit

from check import HOST, ROOT, check


APP = "exhibits"
IMAGE = "exhibits:local"
SERVICE = "http://exhibits.exhibits.svc.cluster.local"
DOCKER = ["docker", "--context", "orbstack"]
KUBE = ["kubectl", "--context", "orbstack", "--request-timeout=30s"]
NS = ["--namespace", APP]


def run(*args, capture=False):
    return subprocess.run(args, cwd=ROOT, check=True,
                          stdout=subprocess.PIPE if capture else None).stdout


def output(*args):
    return run(*args, capture=True).decode().strip()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def guard_api(server):
    endpoint = urlsplit(server)
    try:
        local = ipaddress.ip_address(endpoint.hostname).is_loopback
    except ValueError:
        local = False
    require(endpoint.scheme == "https" and local, f"Not a loopback HTTPS API: {server}")


def guard_hosts(ingresses):
    for item in ingresses:
        meta = item["metadata"]
        if (meta["namespace"], meta["name"]) == (APP, APP):
            continue
        for rule in item["spec"].get("rules", []):
            host = rule.get("host", "")
            if host == HOST or host.endswith("." + HOST) or host == "*.k8s.orb.local":
                raise RuntimeError(f"{host} already claimed by {meta['namespace']}/{meta['name']}")


def kube_json(*args):
    raw = output(*KUBE, "get", *args, "-o", "json")
    return json.loads(raw) if raw else None


def preflight():
    server = output(*KUBE, "config", "view", "--minify", "-o", "jsonpath={.clusters[0].cluster.server}")
    guard_api(server)
    print(f"OrbStack API: {server}", flush=True)
    controller = kube_json("ingressclass", "nginx")["spec"]["controller"]
    require(controller == "k8s.io/ingress-nginx", f"Unexpected nginx controller: {controller}")
    guard_hosts(kube_json("ingress", "-A")["items"])
    existing = set()
    for kind in ("namespace", "deployment", "service", "ingress"):
        scope = [] if kind == "namespace" else NS
        obj = kube_json(kind, APP, *scope, "--ignore-not-found")
        if obj:
            owner = obj["metadata"].get("labels", {}).get("app.kubernetes.io/managed-by")
            require(owner == APP, f"Refusing to adopt {kind}/{APP}")
            existing.add(kind)
    return "deployment" in existing


def apply(filename, names, scope=NS):
    args = [*scope, "-f", "deploy/" + filename]
    targets = output(*KUBE, "create", "--dry-run=client", *args, "-o", "name").splitlines()
    require(targets == names, f"Unexpected targets in {filename}: {targets}")
    run(*KUBE, "apply", *args)


def check_image(sites):
    image = output(*DOCKER, "image", "inspect", IMAGE, "--format", "{{.Id}}")
    local = [*DOCKER, "run", "--rm", "--network", "none", "--pull", "never"]
    run(*local, "--entrypoint", "nginx", image, "-t")
    listing = output(*local, "--entrypoint", "find", image, "/srv", "-type", "f", "-o", "-type", "l")
    expected = {"/srv/" + str(p.relative_to(ROOT)) for root in sites.values()
                for p in root.rglob("*") if p.is_file()}
    require(set(listing.splitlines()) == expected, "Image /srv does not match the public files")
    print(f"Checked image {image} and {len(expected)} public files.", flush=True)
    return image


def verify_pod(image):
    run(*KUBE, "rollout", "status", "deployment/exhibits", *NS, "--timeout=120s", "--request-timeout=150s")
    pods = kube_json("pods", *NS, "-l", "app.kubernetes.io/name=exhibits")["items"]
    active = [p for p in pods if not p["metadata"].get("deletionTimestamp")]
    require(len(active) == 1, "Expected one active Exhibits pod")
    statuses = active[0]["status"].get("containerStatuses", [])
    require(len(statuses) == 1 and statuses[0]["ready"], "Expected one ready container")
    running = statuses[0]["imageID"].removeprefix("docker://")
    require(running == image, f"Pod has {running}, built {image}")
    print(f"Ready: {active[0]['metadata']['name']} running {running}", flush=True)


def verify_ingress():
    guard_hosts(kube_json("ingress", "-A")["items"])
    spec = kube_json("ingress", APP, *NS)["spec"]
    rule = [{"path": "/", "pathType": "Prefix",
             "backend": {"service": {"name": APP, "port": {"number": 80}}}}]
    require(spec["ingressClassName"] == "nginx" and len(spec["rules"]) == 2 and
            {r["host"] for r in spec["rules"]} == {HOST, "*." + HOST} and
            all(r["http"]["paths"] == rule for r in spec["rules"]),
            "Live Ingress must route both exact and wildcard hosts to exhibits:80")


def fetch(host, path, public, *, headers=()):
    # Direct Service checks send the public Host explicitly. Public checks
    # use the real hostname, the system trust store and no redirect following.
    base = "https://" + host if public else SERVICE
    args = ["curl", "-q", "--noproxy", "*", "-sS", "--max-time", "10", "--include"]
    if not public:
        args.extend(["-H", "Host: " + host])
    for header in headers:
        args.extend(["-H", header])
    raw = run(*args, base + path, capture=True)
    head, body = raw.split(b"\r\n\r\n", 1)
    status, fields = head.split(b"\r\n", 1)
    return int(status.split()[1]), BytesHeaderParser().parsebytes(fields), body


def verify_sites(sites, public):
    layer = "trusted HTTPS" if public else SERVICE
    print(f"Checking {layer}", flush=True)
    for host, root in sites.items():
        # Endpoints and the new Ingress may briefly lag a ready pod.
        for attempt in range(10):
            try:
                code, fields, body = fetch(host, "/", public)
                if code == 200 or attempt == 9:
                    break
            except subprocess.CalledProcessError:
                if attempt == 9:
                    raise
            time.sleep(1)
        require(code == 200 and body == (root / "index.html").read_bytes(), f"Wrong root: {host} ({code})")
        require(fields.get("Cache-Control") == "no-cache" and fields.get("ETag"), f"Cache policy: {host}")
        status, _, _ = fetch(host, "/", public, headers=["If-None-Match: " + fields["ETag"]])
        require(status == 304, f"Revalidation failed: {host} ({status})")
        for file in sorted(root.rglob("*")):
            path = "/" + quote(file.relative_to(root).as_posix())
            if file.is_dir():
                code, fields, _ = fetch(host, path + "?probe=1", public)
                require(code == 301 and fields.get("Location") == path + "/?probe=1",
                        f"Wrong directory redirect: {host}{path} ({code}, {fields.get('Location')})")
            else:
                code, fields, body = fetch(host, path, public)
                require(code == 200 and body == file.read_bytes(), f"Wrong bytes: {host}{path} ({code})")
                require(fields.get("Cache-Control") == "no-cache", f"Cache policy: {host}{path}")
        print(f"  {host}: root, bytes, redirects, cache policy and ETag OK", flush=True)

    verify_misses(sites, public)


def verify_misses(sites, public):
    # Use an existing room as the bait: an unanchored pattern would return
    # real content, not a coincidental 404 for another missing directory.
    room = next(host for host in sites if host != HOST)
    slug = room.split(".")[0]
    unknown = next(f"missing-{i}.{HOST}" for i in range(len(sites)) if f"missing-{i}.{HOST}" not in sites)
    deep = "deep." + room
    misses = [unknown, deep, "-" + room, f"{slug}-.{HOST}", f"bad_label.{HOST}", "a" * 64 + "." + HOST]
    if not public:
        misses.extend([room + ".example", room.replace(".k8s.", "xk8s."), "x" + HOST, "127.0.0.1"])
        code, _, body = fetch(room.upper(), "/", False)
        require(code == 200 and body == (sites[room] / "index.html").read_bytes(), "DNS case mismatch")
    for host in misses:
        # Use a valid TLS name for HTTP Host values that aren't DNS labels.
        if public and host not in (unknown, deep):
            code, fields, _ = fetch(HOST, "/", True, headers=["Host: " + host])
        else:
            code, fields, _ = fetch(host, "/", public)
        require(code == 404, f"Expected 404 for {host}, got {code}")
        cache = fields.get("Cache-Control")
        if not public or host == unknown:
            require(cache == "no-cache", f"Missing backend 404 policy: {host}")
        print(f"  {host}: 404, Cache-Control: {cache or 'absent'}", flush=True)
    code, _, _ = fetch(HOST, f"/{slug}/", public)
    require(code == 404, f"Unexpected catalogue path /{slug}/ ({code})")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true", help="Check the existing image and deployment")
    verify = parser.parse_args().verify_only
    sites = check()
    require(len(sites) > 1, "Need at least one room to verify wildcard routing")
    restart = preflight()
    if not verify:
        run(*DOCKER, "build", "--tag", IMAGE, ".")
    image = check_image(sites)
    if not verify:
        apply("namespace.yaml", ["namespace/exhibits"], scope=[])
        apply("kubernetes.yaml", ["deployment.apps/exhibits", "service/exhibits"])
        if restart:
            run(*KUBE, "rollout", "restart", "deployment/exhibits", *NS)
    verify_pod(image)
    verify_sites(sites, public=False)
    if not verify:
        apply("ingress.yaml", ["ingress.networking.k8s.io/exhibits"])
    verify_ingress()
    verify_sites(sites, public=True)


if __name__ == "__main__":
    main()
