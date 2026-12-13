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
