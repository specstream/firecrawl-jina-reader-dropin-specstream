"""The official Firecrawl SDK on SpecStream, with no SpecStream key and nothing spent.

    pip install firecrawl-py
    python tests/firecrawl_sdk_check.py

1. Live: the SDK pointed at https://api.specstream.ai reaches the scrape route and gets its 401 for a made up key.
2. Local: the SDK reads a reply in Firecrawl's shape from the offline fake the tests use.
"""

import importlib.metadata
import pathlib
import sys
import threading
from http.server import ThreadingHTTPServer

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_url2md  # noqa: E402
from firecrawl import Firecrawl  # noqa: E402

print("firecrawl-py", importlib.metadata.version("firecrawl-py"))
try:
    Firecrawl(api_key="fc-made-up-key", api_url="https://api.specstream.ai").scrape("https://example.com", formats=["markdown"])
    sys.exit("live: answered without a valid key")
except Exception as error:  # the SDK raises its own UnauthorizedError
    print("live:", type(error).__name__, str(error)[:110])

server = ThreadingHTTPServer(("127.0.0.1", 0), test_url2md.Fake)
threading.Thread(target=server.serve_forever, daemon=True).start()
doc = Firecrawl(api_key="test_key_placeholder", api_url=f"http://127.0.0.1:{server.server_address[1]}").scrape("https://example.com", formats=["markdown"])
assert doc.markdown == "# Fire page", doc
print("local:", repr(doc.markdown), "from", test_url2md.SEEN[-1][1])
server.shutdown()
