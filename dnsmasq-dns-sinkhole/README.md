# Build a simple DNS Sinkhole with Dnsmasq (EN)

#security #dns #docker #linux #python #fastapi

# DNS Sinkhole
**DNS Sinkhole (or Blackhole DNS) is a security technique where a DNS server intercepts requests for specific domains and returns a controlled response instead of the real IP address**, which is potentially harmful. The returned response might be a non-routable IP address, a standard DNS answer saying that the requested domain does not exist (`NXDOMAIN`, `RCODE 3`) or a logging server's IP (so the attempt is registered for further anaysis). It might be a very useful and cost-effective tool for blocking malware communication with C2 (*Command & Control*) servers and detecting infected devices on our network.

For example, the WannaCry worm attack in 2017 was able to be partially stopped because of the DNS sinkhole technique: it was discovered that the worm (at least its latest variant) queries the `www[dot]ifferfsodp9ifjaposdfjhgosurijfaewrwergwea[dot]testing`domain and encrypts files only if it can't be reached. It worked as a kill switch for the malicious code, so translating the domain to any of the existing sinkhole IPs prevented the encryption.

**One of the best practices is to avoid setting up custom DNS sinkhole from scratch and to use an existing, proven solution** (e.g. [Pi-hole](https://pi-hole.net/), [EvolveDNS](https://www.threatintelligence.com/evolve-dns-sinkhole)). However, this short publication focus on **building a simple mechanism from scratch for educational purposes.**
# Dnsmasq
Our solution is based on [Dnsmasq](https://thekelleys.org.uk/dnsmasq/doc.html). It's a free, lightweight DNS/DHCP server intended for small computer networks. This blog entry skips describing the Dnsmasq's features and installation as there is a lot of materials available online:
- [How to Set Up dnsmasq as a Lightweight DNS Server on Ubuntu](https://oneuptime.com/blog/post/2026-03-02-how-to-set-up-dnsmasq-as-a-lightweight-dns-server-on-ubuntu/view) - probably the most *beginner-friendly* description of the Dnsmasq installation among others from the list presented here.
- [Install and Configure Dnsmasq on Ubuntu 22.04|20.04|18.04](https://computingpost.medium.com/install-and-configure-dnsmasq-on-ubuntu-22-04-20-04-18-04-1919a438e80d) - describes a basic installation of Dnsmasq server on Ubuntu with minimal configuration. The described installation assumes that the default `systemd-resolved` service is disabled but Dnsmasq takes DNS upstream servers from the `/etc/resolv.conf` file and DNS records from the `/etc/hosts` file.
- [DNS sinkhole with dnsmasq on local Linux machine](https://blog.pilosus.org/posts/2024/01/01/dns-sinkhole-with-dnsmasq-on-local-linux-machine/) - this article describes installation of Dnsmasq as a `NetworkManager` plugin instead of a `systemd` service. 
- [Dnsmasq man page](https://thekelleys.org.uk/dnsmasq/docs/dnsmasq-man.html) - official manual page with all available options that the `dnsmasq` service accepts. Almost all of described options can be used in the config file (default: `/etc/dnsmasq.conf`).
# PoC with Docker
![DNS Sinkhole diagram](media/dns-sinkhole.png)

The sinkhole PoC consists of 3 Docker containers connected via dedicated network (`dns-sinkhole-net`). The main idea is to have a dedicated DNS server (based on Dnsmasq) within the network that passes most of DNS queries to the well known public upstream DNS server (Cloudflare in this case). However, if a blacklisted domain is requested, the internal DNS server redirects a client to the internal logging server.

Main system components along with the internal network definition are managed by Docker Compose. TODO: the full solution code is available on GitHub.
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

We're using a very simple dedicated network, so the Dnsmasq DNS server doesn't interfere with the host's DNS resolver (also working on the 53 port number).

The `bridge` driver (it's a default value for Docker networks) means that we're creating a private, internal virtual network on a host that allows connected containers to communicate with each other. Containers are isolated from containers on other Docker networks by default but they still can access external networks (such as the internet) through the host's network connection.

The IPv4 addresses range for this network: `192.168.1.0 - 192.168.1.7` (6 for hosts). Docker assigns the first available address (`192.168.1.1`)  to the gateway by default but we did it explicitly.
## `sinkhole` container
Let's start with the very simple logging server, written in Python/FastAPI. Its only job is to accept and log all HTTP requests (except the *healthcheck* requests sent from Docker) and return a proper response to a client that presumably was redirected here by the DNS sinkhole configuration.

```yml
# docker-compose.yml
# ...
  sinkhole:
    build:
      context: ./sinkhole
      dockerfile: Dockerfile
    container_name: sinkhole
    networks: # No ports configuration necessary as we use the dedicated Docker network.
      dns-sinkhole-net:
        ipv4_address: 192.168.1.4
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost/healthcheck"]
      interval: 5s
      timeout: 5s
      retries: 3
      start_period: 5s
    restart: always
# ...
```

In this case we built our own Docker image, based on the official [python:3.12-slim](https://hub.docker.com/layers/library/python/3.12-slim/images/sha256-e135dd05bcfc574a593c68183a77e58b24bd3753c81262a644603e52a3134a30) image. Both, the `Dockerfile` and the FastAPI server implementation are placed in the `./sinkhole` directory. We also need to remember that the logging server must be up and running before other containers starts. Therefore, the *healthcheck* section is added.

The `./sinkhole/Dockerfile` is pretty standard - it installs required packages and dependencies, copies the application's Python code and runs the `uvicorn` server:

```dockerfile
FROM python:3.12-slim

# Install packages
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv
RUN apt-get update && apt-get install -y --no-install-recommends curl

# Remove local lists of packages downloaded by `apt update`
RUN rm -rf /var/lib/apt/lists/*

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

The FastAPI application is very simple as well. It consists of one *generic* handler that logs the HTTP request's data (client's IP, requested domain and URI path) and returns a static HTML response. The whole application implementation is in a single Python file `./sinkhole/app/main.py`:

```python
#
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
        <span>The DNS request has been logged.</span>
    </body>
</html>
"""


# Note that is wrapper doesn't appear in the official FastAPI documentation 
# (even in the API reference docs). Hence we shouldn't rely on in in the production systems.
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

One thing worth mentioning is the `@app.api_route` wrapper usage. It's done this way so **we don't have to implement separate handlers for different HTTP verbs and paths.** However, keep in mind that this wrapper IS NOT described in the [official documentation](https://fastapi.tiangolo.com/reference/fastapi/) and it's probably part of an internal API and it can change anytime. In addition, one of the AI agent skill points that **it's not a good practice** directly: [Use one HTTP operation per function](https://github.com/fastapi/fastapi/blob/0124309edd2a59c8413716739e267c4f4e6e2d14/fastapi/.agents/skills/fastapi/references/path-operations.md#use-one-http-operation-per-function).

**For simplicity, the logging server listens on port 80 only**, so if we wanted to handler HTTPS requests as well, we would have to listen on port 443 as well.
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
    dns:
      - 192.168.1.2
    networks: # No ports configuration necessary as we use the dedicated Docker network.
      dns-sinkhole-net:
        ipv4_address: 192.168.1.2
    depends_on:
      sinkhole:
        condition: service_healthy
    restart: always
# ...
```

In the example we're using an existing Docker image with Dnsmasq, available on Docker Hub: [dockurr/dnsmasq](https://hub.docker.com/r/dockurr/dnsmasq). According to the documentation we could use several **environment variables for basic configuration.** However, in this case we'll provide a **custom configuration file** (`/etc/dnsmasq.conf`) as we would configure a standalone instance of the server (the configuration is presented below). If we define a custom config file then the Dnsmasq related environment variables will be ignored - it's mentioned in the Docker image's README and it can also be inferred from [`entrypoint.sh`](https://github.com/dockur/dnsmasq/blob/master/entrypoint.sh) script executed on the container's start.

Note that we set the `dns` IP address, so the container users the Dnsmasq resolver instead of the host's resolver.

As presented on the architecture diagram above, the Dnsmasq server depends on the logging server that runs in a separate container (`sinkhole`). Hence we need to add the `depends_on` section. It must be the `service_healthy` condition, along with the proper healthcheck on the `sinkhole`'s side. 

> We can't use a simple `service_started` condition as the `sinkhole` container may be up and running but the FastAPI application might not be ready for accepting HTTP requests, yet. We also can't use the `service_completed_successfully` value as this condition is met only if the required service is COMPLETED (i.e. the prerequisite container exited with `0`)

The `dnsmasq.conf` configuration file looks as follows and it's rather self-explanatory:
```ini
# Never forward A or AAAA queries for plain names, 
# without dots or domain parts, to upstream nameservers.
domain-needed

# Never forward addresses in the non-routed address spaces.
bogus-priv

# Log the results of DNS queries handled by dnsmasq.
log-queries

# Ignore /etc/hosts.
no-hosts

# Don't read /etc/resolv.conf.
# no-resolv

# Set up upstream DNS servers directly. We're going to use 
# Claudeflare's public DNS resolvers.
server=1.1.1.1
server=1.0.0.1

# DNS sinkhole definition: redirect malicious domains to the 
# logging server. In case of any other query type than `A` (e.g. AAAA, TXT)
# do not forward it to the upstream server.
address=/evilya.pl/192.168.1.4
local=/evilya.pl/
```

The CloudFlare's public DNS resolvers are used as the upstream servers: [1.1.1.1](https://www.cloudflare.com/learning/dns/what-is-1.1.1.1/) as the main and `1.0.0.1` as the secondary address. As already mentioned, most options described in the manual can also be used in the configuration file. The `no-resolv` option is commented because the `dnsmasq` service is started with the `--no-resolv` option, in the `entrypoint.sh` script:

```bash
exec dnsmasq "--conf-file=$conf" --keep-in-foreground --log-facility=- --no-resolv
```

The most important configuration is the line `address=/evilya.pl/192.168.1.4` that translates requests to the `evilya.pl` domain to our logging server's IP address. Remember that it's an access control based on blacklists which is it's not a recommended approach in the production systems, but it's good enough for this demonstration.

It only overrides the `A` records. Hence the `local=/evilya.pl/` line is added. Its purpose is to handle any other queries (`AAAA`, `TXT`, etc.) locally, without forwarding them to the upstream servers.
## `client` container
This container pretends to be a workstation within our network that communicates with internet. We want to know if the workstation tries to reach a domain considered harmful. Hence, the container, based on the minimal Linux Alpine image, runs two `wget` requests (one for a legit domain and second for a blacklisted domain).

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
    command: >
      sh -c "
        wget -q -O - snyk.io | grep -E -o '<title>(.+)<\/title>';
        wget -q -O - vilya.pl | grep -E -o '<title>(.+)<\/title>';
        wget -q -O - evilya.pl | grep -E -o '<title>(.+)<\/title>'
      "
# ...
```

As soon as the shell commands are executed the container exists with 0 code. If we want to repeat the commands, we can do that using the `docker compose run client` command.
## Run the test
TODO:
- Follow logs for all 3 containers: `docker compose logs -f client dnsmasq sinkhole`.
# Limitations
Keep in mind that this PoC is very simple and it doesn't cover all possible scenarios. For example:
- **DoH (DNS over HTTPS) requests may bypass our resolver**, because the DNS query is sent inside the HTTPS request (the message type is `application/dns-message`) instead of as a plain-text UDP packet on port 53.
- Malware that communicates with a C2 server might have **IP addresses hardcoded**, so it doesn't need to resolve any names.
- **A client with custom DNS server configuration may bypass our resolver** and the sinkhole, unless we block outbound port 53 on the firewall for everything except the sinkhole.
# References
- [LogicMonitor: DNS Sinkhole](https://www.logicmonitor.com/deep-dive/network-admin-guide/dns-sinkhole)
- [WannaCry Ransomware Campaign: Threat Details and Risk Management](https://cloud.google.com/blog/topics/threat-intelligence/wannacry-ransomware-campaign)
- [Arch Linux: dnsmasq](https://wiki.archlinux.org/title/Dnsmasq)
- [DNS sinkhole with dnsmasq on local Linux machine](https://blog.pilosus.org/posts/2024/01/01/dns-sinkhole-with-dnsmasq-on-local-linux-machine/)
# TODO
- [x] Complete the `dnsmasq` container section
	- [x] Describe the configuration file (`dnsmasq.conf`).
- [x] Describe the `sinkhole` container section (it should be first section).
- [x] Describe the client's container.
- [x] Reduce the IP addresses range in the network configuration.
- [x] Change the malicious domain (I don't want to use my domain as the malicious one).
- [x] Describe the *Limitations* section.
- [ ] Describe the *Run the test section*.
- [ ] Prepare README for the GitHub code.
- [ ] Review the text with ChatGPT and add all required amendments.
- [ ] Publish the text on the blog.

claude --resume b1193dae-f47c-49e8-93be-c09dae1e0378