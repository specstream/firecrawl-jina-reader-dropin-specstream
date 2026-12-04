# Firecrawl and Jina Reader to SpecStream: URL to Markdown in one line

Move URL to Markdown from Firecrawl or Jina Reader to [SpecStream](https://specstream.ai/extract-api?src=gh-firecrawl-jina), the live web data engine, by changing one address. SpecStream answers Firecrawl's v2 scrape and Jina Reader's address form in their own JSON, and its own Extract API reads 20 pages a call. Every page is $0.80 per 1,000, on every route.

| You use today | Change | Reply |
|---|---|---|
| Firecrawl `POST https://api.firecrawl.dev/v2/scrape` | `https://api.specstream.ai/firecrawl/v2/scrape` | Firecrawl's `data.markdown` and `data.metadata` |
| Firecrawl SDKs (`firecrawl-py`, `@mendable/firecrawl-js`) | `api_url` / `apiUrl` = `https://api.specstream.ai` | the SDK's own objects |
| Jina Reader `https://r.jina.ai/<url>` | `https://api.specstream.ai/jina/<url>` | Jina's text, or its JSON `data.title`, `url`, `content` |
| Anything | `POST https://api.specstream.ai/v1/extract` with up to 20 URLs | `data.results[]`: `url`, `status`, `title`, `text`, `published` |

The Extract API is first on TRACE Extract v6 at 88.51% across 2,527 URLs and reads PDF, Word and Excel files as well as pages. When a live page is slow or refuses, the text comes from SpecStream's own dated copy, marked `read_from: archive`.

## One line each

```bash
export SPECSTREAM_API_KEY=your_key      # Agents & API at specstream.ai/workspace

# Firecrawl's own request
curl -s https://api.specstream.ai/firecrawl/v2/scrape -H "Authorization: Bearer $SPECSTREAM_API_KEY" \
  -H "Content-Type: application/json" -d '{"url":"https://example.com","formats":["markdown"]}'

# Jina Reader's address form
curl -s https://api.specstream.ai/jina/https://example.com -H "Authorization: Bearer $SPECSTREAM_API_KEY"

# SpecStream's Extract API, 20 pages a call
curl -s https://api.specstream.ai/v1/extract -H "Authorization: Bearer $SPECSTREAM_API_KEY" \
  -H "Content-Type: application/json" -d '{"urls":["https://example.com","https://specstream.ai/pricing"],"format":"markdown"}'
```

```python
from firecrawl import Firecrawl
firecrawl = Firecrawl(api_key=SPECSTREAM_API_KEY, api_url="https://api.specstream.ai")
doc = firecrawl.scrape("https://example.com", formats=["markdown"])
print(doc.markdown)
```

```ts
const reply = await fetch("https://api.specstream.ai/jina/https://example.com", {
  headers: { Authorization: `Bearer ${process.env.SPECSTREAM_API_KEY}`, Accept: "application/json" },
});
console.log((await reply.json()).data.content);
```

## url2md.py

Standard library only, Python 3.9+.

```bash
git clone https://github.com/specstream/firecrawl-jina-reader-dropin-specstream
cd firecrawl-jina-reader-dropin-specstream

python url2md.py https://example.com                         # Markdown to stdout, through /v1/extract
python url2md.py https://example.com --via firecrawl         # the same page through the Firecrawl route
python url2md.py https://example.com --via jina              # the same page through the Jina Reader route
python url2md.py --from urls.txt --out pages/                # one .md file per page, 20 pages a call
```

Each file opens with its `url`, `title`, `status` and the `published` date the page states, then the Markdown. A page that gives no text says why in `status`: `blocked`, `not_found`, `empty`, `unsupported` or `failed`.

## Test

```bash
python -m unittest discover -s tests -v       # offline, against a local fake of all three routes with null and empty fields
python tests/live_check.py                    # live and free: the three routes answer and ask for a key
pip install firecrawl-py && python tests/firecrawl_sdk_check.py   # the official SDK, live with a made up key, then locally
```

`firecrawl_sdk_check.py` passes with `firecrawl-py` 4.59.0: the SDK set to `https://api.specstream.ai` reaches SpecStream's scrape route, and reads a reply in Firecrawl's shape.

## Prices

New accounts get $2 of free credit, which is 2,000 fast searches or 2,500 pages, with no card. Pages are $0.80 per 1,000 and fast searches $1 per 1,000. The [Monthly Pro Pass](https://specstream.ai/v1/billing/credit-plans/checkout?plan=starter) is $49 a month: 5,000 ready list rows a month and $49 of API credit. [specstream.ai/pricing](https://specstream.ai/pricing)

## Links

* Extract API: [specstream.ai/extract-api](https://specstream.ai/extract-api)
* From Firecrawl: [specstream.ai/migrate/firecrawl](https://specstream.ai/migrate/firecrawl)
* From Jina: [specstream.ai/migrate/jina](https://specstream.ai/migrate/jina)
* Try a page in the browser: [specstream.ai/tools/website-to-markdown](https://specstream.ai/tools/website-to-markdown)
* Every drop-in API (70 APIs on 78 routes): [specstream.ai/migrate](https://specstream.ai/migrate)

## Related data and plans

* Side by side: [SerpApi alternative](https://specstream.ai/alternatives/serpapi), [Exa alternative](https://specstream.ai/alternatives/exa), [Tavily alternative](https://specstream.ai/alternatives/tavily), [Firecrawl alternative](https://specstream.ai/alternatives/firecrawl)
* Open samples with DOIs: [SpecStream tools](https://zenodo.org/records/23904369) and [Open Web Authority 100K](https://zenodo.org/records/24798026)
* API reference, quickstarts and the MCP server: [specstream.ai/docs](https://specstream.ai/docs)
* Every request ready to run in Postman: [SpecStream API collection](https://www.postman.com/specstream-9463290/specstream/collection/b1o0cmn/specstream-api)
* Ready datasets searched in plain words: [dataset finder](https://specstream.ai/tools/dataset-finder)
* Current offers: [specstream.ai/deals](https://specstream.ai/deals)
* Monthly plans: Starter $49, Growth $199 and Scale $499, each fee paid back as API credit; Enterprise from $2,500 a month. Every new account starts with $2 of credit, no card: [specstream.ai/pricing](https://specstream.ai/pricing)

## License

MIT
