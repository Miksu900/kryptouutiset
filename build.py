import concurrent.futures as cf, datetime as dt, email.utils, html, os, re, urllib.request
import xml.etree.ElementTree as ET

# (nimi, kieli, RSS-osoite)
FEEDS = [
    ("Google News", "fi", "https://news.google.com/rss/search?q=kryptovaluutta+OR+bitcoin+OR+kryptovaluutat+when:7d&hl=fi&gl=FI&ceid=FI:fi"),
    ("CoinDesk", "en", "https://www.coindesk.com/arc/outboundfeeds/rss/"),
    ("Cointelegraph", "en", "https://cointelegraph.com/rss"),
    ("Decrypt", "en", "https://decrypt.co/feed"),
    ("The Block", "en", "https://www.theblock.co/rss.xml"),
    ("Bitcoin Magazine", "en", "https://bitcoinmagazine.com/feed"),
]
COINS = {"Bitcoin": r"bitcoin\w*|btc", "Ethereum": r"ethereum\w*|eth|ether",
         "XRP": r"xrp|ripple\w*", "Chainlink": r"chainlink\w*", "XDC": r"xdc",
         "Stellar": r"stellar|xlm"}

def parse(name, lang, data):
    items = []
    for it in ET.fromstring(data).iter("item"):
        title = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        try:
            date = email.utils.parsedate_to_datetime(it.findtext("pubDate"))
            if date.tzinfo is None:
                date = date.replace(tzinfo=dt.timezone.utc)
        except (TypeError, ValueError):
            continue
        if not title or not link.startswith("http"):
            continue
        source = (it.findtext("source") or name).strip()
        desc = ""
        if name != "Google News":
            desc = html.unescape(re.sub(r"<[^>]+>", "", it.findtext("description") or "")).strip()
            if len(desc) > 160:
                desc = desc[:160].rsplit(" ", 1)[0] + "…"
        elif title.endswith(" - " + source):
            title = title[: -len(source) - 3]
        items.append(dict(title=title, link=link, date=date, source=source, lang=lang, desc=desc))
    return items[:40]

def fetch(feed):
    name, lang, url = feed
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (kryptouutiset)"})
        with urllib.request.urlopen(req, timeout=20) as r:
            items = parse(name, lang, r.read())
        print(f"{name}: {len(items)} uutista")
        return items
    except Exception as e:
        print(f"{name}: VIRHE {e}")
        return []

PAGE = """<!doctype html><html lang="fi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="900"><title>Kryptouutiset</title>
<style>
:root{color-scheme:light dark;--bg:#eef1f6;--fg:#14203a;--mut:#56627a;--line:#c9d1e0;--acc:#2440c7}
@media(prefers-color-scheme:dark){:root{--bg:#101728;--fg:#e8ecf6;--mut:#9ca8c2;--line:#2a3554;--acc:#93a7ff}}
*{box-sizing:border-box}body{margin:0 auto;max-width:720px;padding:20px 16px;background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,sans-serif}
h1{font:800 clamp(2rem,9vw,3.2rem)/1 system-ui,sans-serif;letter-spacing:-.03em;margin:8px 0}
p{margin:4px 0;color:var(--mut)}nav{display:flex;flex-wrap:wrap;gap:6px;margin:16px 0}
button,input{font:inherit;color:inherit;border:1px solid var(--line);background:none;border-radius:6px;padding:6px 12px}
input{width:100%}button[aria-pressed=true]{background:var(--acc);border-color:var(--acc);color:var(--bg)}
article{border-top:1px solid var(--line);padding:14px 0}article a{color:var(--fg);font-weight:650;font-size:1.08rem;text-decoration:none}
article a:hover{color:var(--acc);text-decoration:underline}small{color:var(--mut);display:block}[hidden]{display:none}
</style></head><body>
<h1>Kryptouutiset</h1><p>Päivitetty __TIME__. Otsikot vievät alkuperäiseen lähteeseen.</p>
<input id="q" type="search" placeholder="Hae otsikoista" aria-label="Hae otsikoista">
<nav>__BUTTONS__</nav><main>__ITEMS__</main><p id="empty" hidden>Ei osumia. Valitse toinen suodatin tai tyhjennä haku.</p>
<script>
let f="";const q=document.getElementById("q"),a=[...document.querySelectorAll("article")],b=[...document.querySelectorAll("nav button")];
function run(){let n=0;for(const x of a){const ok=(!f||x.dataset.t.split(" ").includes(f))&&x.textContent.toLowerCase().includes(q.value.toLowerCase());x.hidden=!ok;n+=ok}
document.getElementById("empty").hidden=n>0}
b.forEach(x=>x.onclick=()=>{f=x.dataset.f;b.forEach(y=>y.setAttribute("aria-pressed",y===x));run()});q.oninput=run;
document.querySelectorAll("time").forEach(t=>t.textContent=new Date(t.dateTime).toLocaleString("fi-FI",{dateStyle:"short",timeStyle:"short"}));
</script></body></html>"""

def render(items):
    esc = html.escape
    seen, rows = set(), []
    for i in sorted(items, key=lambda x: x["date"], reverse=True):
        key = re.sub(r"\W+", "", i["title"].lower())
        if key in seen:
            continue
        seen.add(key)
        text = i["title"] + " " + i["desc"]
        tags = [i["lang"]] + [c for c, p in COINS.items() if re.search(rf"\b(?:{p})\b", text, re.I)]
        rows.append(f'<article data-t="{" ".join(tags)}"><a href="{esc(i["link"])}" target="_blank" rel="noopener">{esc(i["title"])}</a>'
                    f'<small>{esc(i["source"])}, <time datetime="{i["date"].isoformat()}">{i["date"]:%d.%m. %H:%M} UTC</time></small>'
                    f'<small>{esc(i["desc"])}</small></article>')
        if len(rows) == 150:
            break
    filters = [("", "Kaikki"), ("fi", "Suomeksi"), ("en", "Englanniksi")] + [(c, c) for c in COINS]
    buttons = "".join(f'<button data-f="{k}" aria-pressed="{str(not k).lower()}">{v}</button>' for k, v in filters)
    now = dt.datetime.now(dt.timezone.utc)
    stamp = f'<time datetime="{now.isoformat()}">{now:%d.%m. %H:%M} UTC</time>'
    return PAGE.replace("__TIME__", stamp).replace("__BUTTONS__", buttons).replace("__ITEMS__", "\n".join(rows))

if __name__ == "__main__":
    with cf.ThreadPoolExecutor() as pool:
        items = [i for res in pool.map(fetch, FEEDS) for i in res]
    if not items:
        raise SystemExit("Yhtään uutista ei saatu, vanha sivu jää voimaan.")
    os.makedirs("public", exist_ok=True)
    with open("public/index.html", "w", encoding="utf-8") as f:
        f.write(render(items))
