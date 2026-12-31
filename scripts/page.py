"""Turns the Markdown of the essay into plain HTML pages. It supports only what the essay uses. No scripts, no outside requests."""
import html, re
from diagrams import DIAGRAMS

STYLE = """
:root{--paper:#fbfbf9;--ink:#1d2326;--soft:#59646a;--line:#d9dedc;--tint:#eef2f1;--accent:#0b5d66;--mark:#a43d1f;
--text:Charter,'Bitstream Charter','Sitka Text',Cambria,Georgia,serif;--ui:system-ui,'Segoe UI',Roboto,'Helvetica Neue',sans-serif;--code:ui-monospace,'Cascadia Mono',Consolas,Menlo,monospace}
@media (prefers-color-scheme:dark){:root{--paper:#14191b;--ink:#dfe5e4;--soft:#9aa7aa;--line:#313a3d;--tint:#1d2427;--accent:#7cc4cc;--mark:#eb9a7c}}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;scroll-behavior:smooth}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
body{margin:0;background:var(--paper);color:var(--ink);font:1.125rem/1.62 var(--text);font-variant-numeric:lining-nums}
main{display:grid;grid-template-columns:minmax(1.25rem,1fr) minmax(0,42rem) minmax(1.25rem,1fr);padding:4rem 0 6rem}
main>*{grid-column:2;min-width:0}
h1,h2,h3{line-height:1.22;text-wrap:balance;margin:0}
h1{font-size:clamp(1.85rem,1.3rem + 2.2vw,2.6rem);letter-spacing:-.012em}
h2{font-size:1.6rem;margin-top:3.6rem}
h3{font-size:1.2rem;margin-top:2.2rem}
p,ul,ol,figure,.scroll,pre{margin:1.1rem 0 0}
h1+p{color:var(--soft)}
li{margin-top:.55rem}ul,ol{padding-left:1.4rem}
a{color:var(--accent);text-underline-offset:.16em;text-decoration-thickness:1px}
a:hover{text-decoration-thickness:2px}
:focus-visible{outline:2px solid var(--accent);outline-offset:3px;border-radius:2px}
code{font:.84em var(--code);background:var(--tint);padding:.1em .3em;border-radius:3px;overflow-wrap:break-word}
pre{background:var(--tint);padding:1rem 1.1rem;overflow-x:auto;border-radius:4px;line-height:1.5}
pre code{background:none;padding:0;font-size:.8rem;overflow-wrap:normal}
.scroll{overflow-x:auto}
main>.wide{grid-column:1/-1;justify-self:center;width:min(100% - 2.5rem,54rem)}
table{border-collapse:collapse;width:100%;font:.9rem/1.42 var(--ui);font-variant-numeric:tabular-nums}
th{text-align:left;font-weight:600;color:var(--soft);vertical-align:bottom}
th,td{padding:.5rem .9rem .5rem 0;border-bottom:1px solid var(--line)}
td{vertical-align:top}
.num th:not(:first-child),.num td:not(:first-child){text-align:right;white-space:nowrap}
th:last-child,td:last-child{padding-right:0}
figure svg{display:block;width:100%;height:auto;font-family:var(--ui)}
nav{font:.92rem/1.5 var(--ui);border-block:1px solid var(--line);margin-top:2rem;padding:.9rem 0}
nav summary{cursor:pointer;font-weight:600}
nav ol{margin-top:.4rem}nav li{margin-top:.25rem}
.box{fill:var(--tint);stroke:var(--line)}.key{fill:none;stroke:var(--accent);stroke-width:1.6}.bad{fill:none;stroke:var(--mark);stroke-width:1.6}
.wire{fill:none;stroke:var(--soft);stroke-width:1.3}.dash{stroke-dasharray:4 4}
svg text{fill:var(--ink);font-size:14px}svg .s{fill:var(--soft);font-size:12.5px}svg .b{font-weight:600}svg .m{fill:var(--mark)}
.facts main{grid-template-columns:minmax(1.25rem,1fr) minmax(0,76rem) minmax(1.25rem,1fr)}
.facts main>.wide{grid-column:2;width:100%}.facts table{min-width:52rem;font-size:.84rem}.facts td a{overflow-wrap:anywhere}
@media (max-width:44rem){body{font-size:1.06rem}figure{overflow-x:auto}figure svg{min-width:40rem}table.num{font-size:.76rem}table.num th,table.num td{padding-right:.4rem}}
@media print{nav{display:none}body{font-size:11pt}}
"""
SITE = "https://rubenjohnmendoza-dev.github.io/essays/"
FOLDER = "01-probing-mcp-write-tools"
DESCRIPTION = "What 23 write tools of 4 official MCP servers did when calls were repeated, lost, raced and undone, how a model checker helped, and what was wrong in my own work."


def inline(s):
    keep = []
    s = re.sub(r"`([^`]+)`", lambda m: keep.append(f"<code>{html.escape(m[1], False)}</code>") or f"\0{len(keep) - 1}\0", s)
    s = s.replace("<br>", "\1").replace("\\|", "|")
    s = html.escape(s, False).replace("\1", "<br>")
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{html.escape(target(m[2]))}">{m[1]}</a>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\w)\*(\S(?:.*?\S)?)\*(?!\w)", r"<em>\1</em>", s)
    return re.sub(r"\0(\d+)\0", lambda m: keep[int(m[1])], s)


target = lambda url: {"fact-check.md": "fact-check.html"}.get(url, url)
slug = lambda s: re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def table(lines):
    cut = lambda l: [c.strip() for c in re.split(r"(?<!\\)\|", l.strip().strip("|") if not l.startswith("|  |") else l.strip()[1:-1])]
    head, body = cut(lines[0]), [cut(l) for l in lines[2:]]
    numeric = all(re.match(r"^\W*(\d|not measured)", c) for r in body for c in r[1:])
    row = lambda cells, tag: "<tr>" + "".join(f'<{tag}{" scope=col" if tag == "th" else ""}>{inline(c)}</{tag}>' for c in cells) + "</tr>"
    wide = " wide" if len(head) > 3 else ""
    return f'<div class="scroll{wide}" tabindex="0" role="region" aria-label="Table"><table{" class=num" if numeric else ""}><thead>{row(head, "th")}</thead><tbody>{"".join(row(r, "td") for r in body)}</tbody></table></div>'


def body(text):
    out, heads, lines, i, pictures = [], [], re.sub(r"<!--.*?-->", "", text).split("\n"), 0, iter(DIAGRAMS)
    while i < len(lines):
        l = lines[i]
        if not l.strip():
            i += 1
        elif l.startswith("```"):
            end = next(j for j in range(i + 1, len(lines)) if lines[j].startswith("```"))
            if l == "```mermaid":
                out.append(f'<figure class="wide" tabindex="0">{next(pictures)}</figure>')
            else:
                out.append(f'<pre tabindex="0"><code>{html.escape(chr(10).join(lines[i + 1:end]), False)}</code></pre>')
            i = end + 1
        elif m := re.match(r"(#{1,3}) (.+)", l):
            n = len(m[1])
            if n == 2:
                heads.append(m[2])
            out.append(f'<h{n} id="{slug(m[2])}">{inline(m[2])}</h{n}>')
            i += 1
        elif l.startswith("|"):
            end = next((j for j in range(i, len(lines)) if not lines[j].startswith("|")), len(lines))
            out.append(table(lines[i:end]))
            i = end
        elif m := re.match(r"(- |\d+\. )", l):
            tag, mark, items = ("ul", "- ") if l[0] == "-" else ("ol", None), None, []
            tag = tag[0]
            # An empty line between two items doesn't end the list.
            while i < len(lines) and (re.match(r"- " if tag == "ul" else r"\d+\. ", lines[i]) or (not lines[i].strip() and i + 1 < len(lines) and re.match(r"- " if tag == "ul" else r"\d+\. ", lines[i + 1]))):
                if lines[i].strip():
                    items.append(re.sub(r"^(- |\d+\. )", "", lines[i]))
                i += 1
            out.append(f"<{tag}>" + "".join(f"<li>{inline(x)}</li>" for x in items) + f"</{tag}>")
        else:
            out.append(f"<p>{inline(l)}</p>")
            i += 1
    if next(pictures, None) and heads and "<figure" in "".join(out):
        raise SystemExit("There are more pictures than diagrams in the essay")
    return out, heads


def document(title, description, path, kind, parts):
    e = lambda s: html.escape(s)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer">
<meta name="color-scheme" content="light dark">
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
<link rel="canonical" href="{SITE}{path}">
<meta property="og:type" content="{'article' if kind == 'essay' else 'website'}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{SITE}{path}">
<link rel="icon" href="data:,">
<style>{STYLE}</style>
</head>
<body class="{kind}">
<main>
{chr(10).join(parts)}
</main>
</body>
</html>
"""


def landing(essay, words):
    title = re.search(r"^# (.+)", essay, re.M)[1]
    return document("Essays by Ruben John Mendoza", "Long-form technical writing about AI agents and MCP tools, with the source of every number.", "", "home", [
        "<h1>Essays</h1>",
        "<p>By Ruben John Mendoza. Technical writing about AI agents and the tools they use. Every number links to its source.</p>",
        f'<h2><a href="{FOLDER}/">{html.escape(title)}</a></h2>',
        f"<p>{DESCRIPTION}</p>",
        f'<p><small>31 December 2026. About {round(words, -2):,} words with tables. <a href="{FOLDER}/fact-check.html">Fact check</a> and <a href="{FOLDER}/source.md">Markdown source</a></small></p>',
        '<p><small>More work: <a href="https://github.com/rubenjohnmendoza-dev/AI-Portfolio-2027">AI Portfolio 2027</a>. The scripts that check this site: <a href="https://github.com/rubenjohnmendoza-dev/essays">GitHub</a>.</small></p>'])


def page(text, kind):
    parts, heads = body(text)
    title = re.search(r"^# (.+)", text, re.M)[1]
    if kind == "essay":
        nav = "".join(f'<li><a href="#{slug(h)}">{inline(h)}</a></li>' for h in heads)
        parts.insert(2, f"<nav aria-label=\"Contents\"><details><summary>Contents</summary><ol>{nav}</ol></details></nav>")
    else:
        parts.insert(1, '<p><a href="index.html">Back to the essay</a></p>')
    if kind == "essay":
        parts.append('<p><a href="../">All essays</a></p>')
        return document(title, DESCRIPTION, f"{FOLDER}/", kind, parts)
    return document(f"{title}: probing MCP write tools", "Every number in the essay, with its file, line and commit.", f"{FOLDER}/fact-check.html", kind, parts)
