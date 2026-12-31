"""The three diagrams of the essay as SVG, in the order of its mermaid blocks. Drawn by hand, so that the page needs no script."""

ARROW = '<defs><marker id="{0}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 1 9 5 0 9z" fill="var(--soft)"/></marker></defs>'


def box(x, y, w, h, lines, css="box", bold=False):
    top = y + h / 2 - (len(lines) - 1) * 9 + 5
    text = "".join(f'<text x="{x + w / 2}" y="{top + i * 18}" text-anchor="middle"{" class=b" if bold else ""}>{t}</text>' for i, t in enumerate(lines))
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" class="{css}"/>{text}'


def wire(d, mark, dash=False):
    return f'<path d="{d}" class="wire{" dash" if dash else ""}" marker-end="url(#{mark})"/>'


def label(x, y, t, css="s", anchor="middle"):
    return f'<text x="{x}" y="{y}" class="{css}" text-anchor="{anchor}">{t}</text>'


def svg(w, h, title, parts, mark):
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{title}">{ARROW.format(mark)}{"".join(parts)}</svg>'


def race():
    xs, names = [75, 240, 420, 600, 765], [["Agent A"], ["Server process 1"], ["a.txt"], ["Server process 2"], ["Agent B"]]
    p = [f'<line x1="{x}" y1="44" x2="{x}" y2="372" class="wire" opacity=".45"/>' for x in xs]
    p += [box(x - 66, 8, 132, 36, n, bold=True) for x, n in zip(xs, names)]
    steps = [(0, 1, 82, "edit one to uno", 0), (4, 3, 82, "edit two to dos", 0), (1, 2, 128, "read “one two”", 0), (3, 2, 158, "read “one two”", 0), (1, 2, 204, "write “uno two”", 0), (3, 2, 244, "write “one dos”", 0), (1, 0, 296, "success", 1), (3, 4, 296, "success", 1)]
    for a, b, y, t, dash in steps:
        s = 1 if xs[b] > xs[a] else -1
        p += [wire(f"M{xs[a] + 3 * s} {y}H{xs[b] - 4 * s}", "a1", dash), label((xs[a] + xs[b]) / 2, y - 8, t)]
    p += [f'<rect x="282" y="326" width="276" height="36" rx="4" style="fill:var(--paper)" class="bad"/>', label(420, 349, "“uno” is gone, and nobody was told", "m")]
    return svg(840, 380, "Two agents edit one file through two server processes. Both are told that it worked, and one edit is lost", p, "a1")


def pipeline():
    p = [box(10, 20, 130, 48, ["Probe data"]), box(195, 20, 150, 48, ["Measured contract", "of each tool"]), box(195, 130, 150, 48, ["Workflow"]),
         box(410, 75, 130, 54, ["Can it", "go wrong?"], "key", True), box(400, 210, 150, 48, ["Repair:", "one operator"]),
         box(640, 20, 190, 48, ["No safe plan:", "not started"], "bad"), box(640, 120, 190, 48, ["Mediator runs", "the plan"]),
         box(610, 222, 110, 42, ["MCP servers"]), box(745, 222, 85, 42, ["A person"])]
    p += [wire(d, "a2") for d in ("M140 44H191", "M345 44C385 44 385 90 406 92", "M345 154C385 154 385 114 406 112", "M456 129V206", "M494 210V133", "M540 92C590 92 590 44 636 44", "M540 112C590 112 590 144 636 144", "M690 168V218", "M787 168V218")]
    p += [label(448, 176, "counterexample", anchor="end"), label(502, 176, "check again", anchor="start"), label(598, 84, "nothing left to try", anchor="start"), label(578, 146, "safe", anchor="end"), label(782, 200, "not sure", anchor="end")]
    return svg(840, 272, "Probe data gives contracts. A checker looks for ways a workflow goes wrong, a repair answers each one, and a mediator runs the safe plan", p, "a2")


def repair():
    found = ["Ship goes out with no approval", "The agent repeats the shipment", "Ship: answer lost, sent again", "Reserve: answer lost, sent again", "Reserve refused, shipment still out", "A person says no, reservation left over", "The undo is retried past the budget"]
    fix = ["ask-first", "recognise-repeats", "lookup-before-retry", "stable-key", "reorder: ship goes last", "add-undo", "limit-calls"]
    p = [label(170, 18, "What the checker found", "b"), label(610, 18, "What the repair added", "b")]
    for i, (a, b) in enumerate(zip(found, fix)):
        y = 32 + i * 48
        p += [box(10, y, 320, 34, [f"{i + 1}. {a}"]), box(490, y, 240, 34, [b], "key"), wire(f"M330 {y + 17}H486", "a3")]
        p += [wire(f"M490 {y + 25}C410 {y + 28} 410 {y + 58} 334 {y + 59}", "a3", True)] if i < 6 else []
    p += [box(210, 384, 420, 38, ["No counterexample left: reserve, then ship"], bold=True), wire("M610 354V380", "a3")]
    return svg(840, 430, "Seven counterexamples and the operator that answers each one. The final order is reserve, then ship", p, "a3")


DIAGRAMS = [race(), pipeline(), repair()]
