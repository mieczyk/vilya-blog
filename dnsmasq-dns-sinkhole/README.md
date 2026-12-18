# Build a simple DNS Sinkhole with Dnsmasq (EN)

#security #dns #docker #linux #python #fastapi

# DNS Sinkhole
**DNS Sinkhole (or DNS blackholing) is a security technique where a DNS server intercepts requests for specific domains and returns a controlled response instead of the real (potentially malicious) IP address**. The returned response might be a non-routable IP address, a standard DNS answer saying that the requested domain does not exist (`NXDOMAIN`, `RCODE 3`) or a logging server's IP (so the attempt is registered for further analysis). It can be a very useful and cost-effective tool for blocking malware communication with C2 (*Command & Control*) servers and detecting infected devices on our network.

For example, the WannaCry ransomware outbreak in 2017 was partially stopped thanks to sinkholing: researchers discovered that the worm sends an HTTP request to the unregistered domain `www[dot]iuqerfsodp9ifjaposdfjhgosurijfaewrwergwea[dot]com` and encrypts files only if the request fails. Once the domain was registered and pointed to a sinkhole server, it acted as a kill switch for the malicious code. Note that in this case returning `NXDOMAIN` or a non-routable address wouldn't help: the sinkhole had to respond to the request.

Later variants used different kill-switch domains, e.g. `www[dot]ifferfsodp9ifjaposdfjhgosurijfaewrwergwea[dot]com` and `www[dot]ifferfsodp9ifjaposdfjhgosurijfaewrwergwea[dot]test`. The last one is particularly interesting, because **`.test` is a reserved top-level domain**, so nobody can register it. Such a domain can only be *activated* by a DNS sinkhole on a resolver that we control.

**One of the best practices is to avoid setting up a custom DNS sinkhole from scratch and to use an existing, proven solution** (e.g. [Pi-hole](https://pi-hole.net/), [EvolveDNS](https://www.threatintelligence.com/evolve-dns-sinkhole)). However, this short publication focuses on **building a simple mechanism from scratch for educational purposes.**

# Dnsmasq
Our solution is based on [Dnsmasq](https://thekelleys.org.uk/dnsmasq/doc.html). It's a **free, lightweight DNS/DHCP server intended for small computer networks.** This blog entry skips describing Dnsmasq's features and installation as plenty of material is available online:
- [How to Set Up Dnsmasq as a Lightweight DNS Server on Ubuntu](https://oneuptime.com/blog/post/2026-03-02-how-to-set-up-dnsmasq-as-a-lightweight-dns-server-on-ubuntu/view) - the most *beginner-friendly* installation guide in this list.
- [Install and Configure Dnsmasq on Ubuntu 22.04|20.04|18.04](https://computingpost.medium.com/install-and-configure-dnsmasq-on-ubuntu-22-04-20-04-18-04-1919a438e80d) - describes a basic installation of a Dnsmasq server on Ubuntu with minimal configuration. The described installation assumes that the default `systemd-resolved` service is disabled and Dnsmasq takes DNS upstream servers from the `/etc/resolv.conf` file and DNS records from the `/etc/hosts` file (which is Dnsmasq's default behaviour).
- [DNS sinkhole with Dnsmasq on local Linux machine](https://blog.pilosus.org/posts/2024/01/01/dns-sinkhole-with-dnsmasq-on-local-linux-machine/) - this article describes the installation of Dnsmasq as a `NetworkManager` plugin instead of a `systemd` service. It also shows how to actually build a DNS sinkhole that returns a non-routable IP address if necessary.
- [Dnsmasq man page](https://thekelleys.org.uk/dnsmasq/docs/dnsmasq-man.html) - official manual page with all available options that the `dnsmasq` application accepts. Described options can be put in the config file (default on Linux: `/etc/dnsmasq.conf`) as long options without the leading `--`.

# PoC with Docker
![DNS Sinkhole diagram](media/dns-sinkhole.png)

The sinkhole PoC consists of three Docker containers connected via a dedicated network (`dns-sinkhole-net`). The main idea is to have a dedicated DNS server (based on Dnsmasq) within the network that forwards most of the DNS queries to the well-known public upstream DNS servers (Cloudflare in this case). However, **if a blocklisted domain is requested, the internal DNS server responds with the IP address of the internal logging server instead of the real one.**

Main system components, along with the internal network, are defined and run by Docker Compose. The full solution's code is available on [GitHub](https://github.com/mieczyk/vilya-blog/blob/dnsmasq-dns-sinkhole/dnsmasq-dns-sinkhole).

## `dns-sinkhole-net` network
```yml
# docker-compose.yml
# ...
networks:
  dns-sinkhole-net:
    driver: bridge
    ipam:
      config:
        - subnet: 192.168.1.0/29
          gateway: 192.168.1.1
# ...
```

We're using a very simple dedicated network, so we can **assign static IP addresses to the containers.**

The `bridge` driver (it's the default driver for Docker networks) means that **we're creating a private, internal virtual network on the host that allows connected containers to communicate with each other.** Containers are isolated from those on other Docker networks by default, but they can still access external networks (such as the internet) through the host's network connection.

The IPv4 addresses range for this network: `192.168.1.0 - 192.168.1.7` (6 for hosts). Docker assigns the first available address (`192.168.1.1`) to the gateway by default but we did it explicitly.

> [!WARNING]
> The `192.168.1.0/29` subnet may overlap with the local network (many home routers use `192.168.1.0/24` with `192.168.1.1` as the gateway). In that case, the host may lose access to those addresses, including the router, while the Docker network exists. If so, choose a different range, e.g. `172.28.0.0/29`.

## `sinkhole` container
Let's start with a very simple logging server, written in Python/FastAPI. Its only job is to accept and log most of the HTTP requests (except the *healthcheck* requests sent from Docker) and return a proper response to a client that has presumably been redirected here by the DNS sinkhole configuration.

```yml
# docker-compose.yml
# ...
  sinkhole:
    build:
      context: ./sinkhole
      dockerfile: Dockerfile
    container_name: sinkhole
    networks:
      dns-sinkhole-net:
        ipv4_address: 192.168.1.4
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost/healthcheck"]
      interval: 3s
      timeout: 3s
      retries: 3
      start_period: 3s
    restart: always
# ...
```

In this case we build our own Docker image, based on the official [python:3.12-slim](https://hub.docker.com/layers/library/python/3.12-slim/images/sha256-e135dd05bcfc574a593c68183a77e58b24bd3753c81262a644603e52a3134a30) image. Both the `Dockerfile` and the FastAPI application are placed in the `./sinkhole` directory.

The `./sinkhole/Dockerfile` is pretty standard - it installs required packages and dependencies, copies the application's Python code and runs the `uvicorn` server:

```dockerfile
FROM python:3.12-slim

# Install uv binary.
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

# Install packages and remove local lists of packages downloaded by `apt update`
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install dependencies
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# Copy the application
COPY app/ ./app

# No buffering for stdout and stderr output
ENV PYTHONUNBUFFERED=1

# Run the application
CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "80"]
```

The FastAPI application is very simple as well. It consists of one *generic* handler that logs the HTTP request's data (client's IP, requested domain and URI path) and returns a static HTML response. The whole application lives in a single Python file: `./sinkhole/app/main.py`:

```python
import logging

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(title="DNS sinkhole")

HTML_RESPONSE = """
<html>
    <head>
        <title>DNS Sinkhole response</title>
    </head>
    <body>
        <span>The request has been logged.</span>
    </body>
</html>
"""


# Note that this decorator doesn't appear in the official FastAPI documentation 
# (even in the API reference docs). Hence we shouldn't rely on it in the production systems.
@app.api_route(
    "/{path:path}",
    methods=["GET", "POST", "PUT", "DELETE", "HEAD"],
    response_class=HTMLResponse,
)
async def log_request(request: Request, path: str):
    client_ip = request.client.host if request.client else "unknown"
    hostname = request.headers.get("host", "").split(":")[0].lower()

    # Ignore healthcheck requests.
    if path.lower() != "healthcheck":
        logger.info(
            f"{request.method} /{path} | REQUESTED DOMAIN: {hostname} | CLIENT: {client_ip}"
        )

    return HTML_RESPONSE
```

One thing worth mentioning is the use of the `@app.api_route` decorator. It's done this way so **we don't have to implement separate handlers for different HTTP verbs and paths.** However, keep in mind that this decorator **is not** described in the [official documentation](https://fastapi.tiangolo.com/reference/fastapi/), so it may change at any time. In addition, FastAPI's official AI agent skill explicitly calls it bad practice: [Use one HTTP operation per function](https://github.com/fastapi/fastapi/blob/0124309edd2a59c8413716739e267c4f4e6e2d14/fastapi/.agents/skills/fastapi/references/path-operations.md#use-one-http-operation-per-function).


> [!WARNING]  
> For simplicity, the logging server listens on port 80 only.

## `dnsmasq` container
```yml
# docker-compose.yml
# ...
services:
  dnsmasq:
    image: dockurr/dnsmasq
    container_name: dnsmasq
    volumes:
      - ./dnsmasq/dnsmasq.conf:/etc/dnsmasq.conf
    networks:
      dns-sinkhole-net:
        ipv4_address: 192.168.1.2
    restart: always
# ...
```

In this example, we use an existing Docker image with Dnsmasq, available on Docker Hub: [dockurr/dnsmasq](https://hub.docker.com/r/dockurr/dnsmasq). According to the documentation, we can use several **environment variables for basic configuration.** However, in this case we provide a **custom configuration file** (`/etc/dnsmasq.conf`) just as we would for a standalone instance of the server (the configuration is presented below).

If we provide a custom config file, the Dnsmasq-related environment variables are ignored. This is mentioned in the Docker image's README and it can also be inferred from the [`entrypoint.sh`](https://github.com/dockur/dnsmasq/blob/master/entrypoint.sh) script, executed when the container starts.

The `dnsmasq.conf` configuration file looks as follows and is fairly self-explanatory:
```ini
# Never forward A or AAAA queries for plain names,
# without dots or domain parts, to upstream nameservers.
domain-needed

# Answer reverse lookups for private IP ranges locally instead of forwarding them upstream.
bogus-priv

# Log the results of DNS queries handled by dnsmasq.
log-queries

# Ignore /etc/hosts.
no-hosts

# Don't read /etc/resolv.conf.
# no-resolv

# Set up upstream DNS servers directly. We're going to use
# Cloudflare's public DNS resolvers.
server=1.1.1.1
server=1.0.0.1

# DNS sinkhole definition: answers only A queries for malicious domains with the logging server's IP.
address=/evilya.pl/192.168.1.4

# Don't forward queries of any type other than A (e.g. AAAA, TXT) for this domain.
local=/evilya.pl/
```

Cloudflare's public DNS resolvers are used as the upstream servers: [1.1.1.1](https://www.cloudflare.com/learning/dns/what-is-1.1.1.1/) and `1.0.0.1` (Dnsmasq picks whichever responds faster).

As already mentioned, most options described in the manual can also be used in the configuration file. The `no-resolv` option is commented out because the `dnsmasq` process is started with the `--no-resolv` option, in the `entrypoint.sh` script:

```bash
exec dnsmasq "--conf-file=$conf" --keep-in-foreground --log-facility=- --no-resolv
```

The most important configuration is the line `address=/evilya.pl/192.168.1.4`. It answers `A` queries for the `evilya.pl` domain (and its subdomains) with our logging server's IP address. It's a blocklist-based form of access control, which on its own isn't sufficient in production, but it's good enough for this demonstration.

**Since Dnsmasq 2.86, the `address` setting overrides only the `A` records and other record types (`AAAA`, `TXT`, etc.) are forwarded upstream by default.** Hence the `local=/evilya.pl/` line is added, so queries of any type other than `A` are answered locally.

## `client` container
This container pretends to be a workstation within our network that communicates with the internet. We want to know if the workstation tries to reach a domain considered harmful. Hence, the container, based on the minimal Alpine Linux image, runs three `wget` requests (two for legitimate domains and one for a blocklisted domain).

```yml
# docker-compose.yml
# ...
  client:
    image: alpine:latest
    container_name: client
    dns:
      - 192.168.1.2
    networks:
      dns-sinkhole-net:
        ipv4_address: 192.168.1.3
    depends_on:
      dnsmasq:
        condition: service_started
      sinkhole:
        condition: service_healthy
    command: >
      sh -c "
        wget -q -O - snyk.io | grep -E -o '<title>(.+)<\/title>';
        wget -q -O - vilya.pl | grep -E -o '<title>(.+)<\/title>';
        wget -q -O - evilya.pl | grep -E -o '<title>(.+)<\/title>'
      "
# ...
```

The most important setting in this case is the `dns` setting - **it tells the client to use our Dnsmasq server instead of the default resolver.** One more thing worth mentioning: on a user-defined network, the container's `/etc/resolv.conf` points to Docker's embedded DNS at `127.0.0.11`. That resolver forwards external names to the DNS server given in the `dns` configuration (`192.168.1.2` in this case).

As the diagram shows, the client's request ends up at the logging server, so it must be up and running before the first request is sent. Hence, we need to add the `depends_on` section:
- It must be the `service_healthy` condition for the `sinkhole` container, along with the proper healthcheck on the `sinkhole` side.
- It's sufficient to use the `service_started` condition for the `dnsmasq` container, as it starts almost immediately.

> [!NOTE]
> We can't use a simple `service_started` condition for the `sinkhole` container, because the FastAPI application needs some time to start. We also can't use the `service_completed_successfully` value as this condition is met only if the required service **has completed** (i.e. the prerequisite container exited with `0`).

As soon as the shell commands are executed, the container exits. If we want to repeat the HTTP requests, we can do so using the `docker compose run --rm client` command.

## Run the test
1. Remove the old containers: `docker compose down`.
2. Build and start all containers: `docker compose up --build -d`.
3. Verify the log entries for all three containers: `docker compose logs`.

```console
...
client  | <title>Snyk AI Security Platform | Secure Code, Agents &amp; Apps | Snyk</title>
client  | <title>vilya &#8211; Cyberbezpieczeństwo okiem programisty</title>
client  | <title>DNS Sinkhole response</title>
...
```

The `client` container's logs show that the third request (for the `evilya.pl` domain) returned HTML content from our internal logging server (`<title>DNS Sinkhole response</title>`).

```console
...
dnsmasq  | dnsmasq[6]: query[A] evilya.pl from 192.168.1.3
dnsmasq  | dnsmasq[6]: config evilya.pl is 192.168.1.4
dnsmasq  | dnsmasq[6]: query[AAAA] evilya.pl from 192.168.1.3
dnsmasq  | dnsmasq[6]: config evilya.pl is NODATA-IPv6
...
```

The Dnsmasq logs show that the `A` query for `evilya.pl` was answered locally from the configuration with the logging server's IP (`192.168.1.4`) instead of being forwarded upstream. Note that the response to the `AAAA` query is `NODATA-IPv6`, as expected.

```console
...
sinkhole  | 2026-12-18 18:48:18,744 INFO: GET / | REQUESTED DOMAIN: evilya.pl | CLIENT: 192.168.1.3
...
```

Our logging server received the request and logged it, as expected.

# Limitations
Keep in mind that **this PoC is very simple and doesn't cover all possible scenarios.** For example:
- **DoH (DNS over HTTPS) requests may bypass our resolver**, because the DNS query is sent inside the HTTPS request (the message type is `application/dns-message`) instead of a plain-text query on port 53 (UDP/TCP).
- Malware that communicates with a C2 server might have **hardcoded IP addresses**, so it doesn't need to resolve any names.
- **A client with a custom DNS server configuration may bypass our resolver** and the sinkhole, unless we block outbound port 53 at the firewall for everything except our DNS resolver.

# References
- [LogicMonitor: DNS Sinkhole](https://www.logicmonitor.com/deep-dive/network-admin-guide/dns-sinkhole)
- [WannaCry Ransomware Campaign: Threat Details and Risk Management](https://cloud.google.com/blog/topics/threat-intelligence/wannacry-ransomware-campaign)
- [Arch Linux: Dnsmasq](https://wiki.archlinux.org/title/Dnsmasq)
- [DNS sinkhole with Dnsmasq on local Linux machine](https://blog.pilosus.org/posts/2024/01/01/dns-sinkhole-with-dnsmasq-on-local-linux-machine/)
- [Dnsmasq man page](https://thekelleys.org.uk/dnsmasq/docs/dnsmasq-man.html)