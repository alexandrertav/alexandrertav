"""Render aggregate profile cards from the authenticated owner's GitHub data."""

from collections import Counter
from html import escape
import json
from math import tau
from pathlib import Path
import subprocess


OWNER = "alexandrertav"
OUTPUT = Path(__file__).resolve().parents[2] / "profile" / "aero"
PAGE = "pageInfo { hasNextPage endCursor }"
LANGUAGES = "edges { size node { name color } } " + PAGE


def query(document, **variables):
    payload = json.dumps({"query": document, "variables": variables})
    result = subprocess.run(
        ["gh", "api", "graphql", "--input", "-"], input=payload,
        stdout=subprocess.PIPE, check=True, encoding="utf-8",
    )
    response = json.loads(result.stdout)
    if response.get("errors"):
        raise RuntimeError("GitHub returned incomplete data.")
    return response["data"]


def repository_totals():
    totals, sizes = Counter(), Counter()
    colors = {}
    cursor = None
    while True:
        document = """
          query($cursor: String) {
            viewer {
              login
              repositories(first: 50, after: $cursor, ownerAffiliations: [OWNER], isFork: false) {
                nodes { id isPrivate stargazerCount languages(first: 100) { LANGUAGE_FIELDS } }
                PAGE_FIELDS
              }
            }
          }
        """.replace("LANGUAGE_FIELDS", LANGUAGES).replace("PAGE_FIELDS", PAGE)
        viewer = query(document, cursor=cursor)["viewer"]
        if viewer["login"].lower() != OWNER:
            raise RuntimeError("Authenticate as the profile owner.")
        repos = viewer["repositories"]
        for repo in repos["nodes"]:
            totals["repos"] += 1
            totals["private"] += int(repo["isPrivate"])
            totals["stars"] += repo["stargazerCount"]
            languages = repo["languages"]
            while True:
                for entry in languages["edges"]:
                    name = entry["node"]["name"]
                    sizes[name] += entry["size"]
                    colors[name] = entry["node"]["color"] or "#98a6b5"
                if not languages["pageInfo"]["hasNextPage"]:
                    break
                more = """
                  query($id: ID!, $cursor: String!) {
                    node(id: $id) { ... on Repository { languages(first: 100, after: $cursor) { FIELDS } } }
                  }
                """.replace("FIELDS", LANGUAGES)
                languages = query(more, id=repo["id"], cursor=languages["pageInfo"]["endCursor"])["node"]["languages"]
        if not repos["pageInfo"]["hasNextPage"]:
            break
        cursor = repos["pageInfo"]["endCursor"]
    if not totals["private"]:
        raise RuntimeError("Private repositories are inaccessible. Check PROFILE_STATS_TOKEN.")
    return totals, sizes, colors


def contribution_totals():
    viewer = query("{ viewer { pullRequests { totalCount } issues { totalCount } } }")["viewer"]
    # Search returns the all-time count for indexed default branches, across accessible owners.
    result = subprocess.run(
        ["gh", "api", f"search/commits?q=author%3A{OWNER}&per_page=1",
         "--jq", "{count: .total_count, incomplete: .incomplete_results}"],
        stdout=subprocess.PIPE, check=True, encoding="utf-8",
    )
    commits = json.loads(result.stdout)
    if commits["incomplete"]:
        raise RuntimeError("GitHub returned a partial commit search. Retry the update.")
    return commits["count"], viewer["pullRequests"]["totalCount"], viewer["issues"]["totalCount"]


MOTION_STYLE = (
    '@media (prefers-reduced-motion:no-preference){'
    '.gleam{display:inline;animation:sweep 1s ease-in-out 1}'
    '.bar-cover{display:inline;animation:reveal 1s ease-out 1;transform:translateX(376px)}}'
    '@keyframes sweep{from{transform:translateX(0)}to{transform:translateX(530px)}}'
    '@keyframes reveal{from{transform:translateX(0)}to{transform:translateX(376px)}}'
)


def card(title, subtitle, elements):
    return "\n".join([
        '<svg xmlns="http://www.w3.org/2000/svg" width="420" height="204" viewBox="0 0 420 204" role="img">',
        f'<title>{escape(title)}</title><desc>{escape(subtitle)}</desc>',
        '<defs>'
        '<linearGradient id="glass" x2=".8" y2="1">'
        '<stop stop-color="#d1eff9" stop-opacity=".94"/><stop offset=".38" stop-color="#f3fdff" stop-opacity=".95"/>'
        '<stop offset=".7" stop-color="#a5dfe9" stop-opacity=".94"/><stop offset="1" stop-color="#a2e1ce" stop-opacity=".92"/></linearGradient>'
        '<linearGradient id="rim" x2=".45" y2="1"><stop stop-color="#f9ffff"/><stop offset=".36" stop-color="#7dc5db"/>'
        '<stop offset=".55" stop-color="#fff"/><stop offset="1" stop-color="#378b9b"/></linearGradient>'
        '<linearGradient id="reflection" x2=".15" y2="1"><stop stop-color="#fff" stop-opacity=".72"/>'
        '<stop offset="1" stop-color="#fff" stop-opacity=".08"/></linearGradient>'
        '<linearGradient id="chrome" x2="0" y2="1" gradientUnits="objectBoundingBox">'
        '<stop stop-color="#399cba"/><stop offset=".55" stop-color="#065a81"/>'
        '<stop offset=".78" stop-color="#064b71"/><stop offset="1" stop-color="#2d9bb4"/></linearGradient>'
        '<linearGradient id="gleam" x1="0%" y1="10%" x2="100%" y2="0%">'
        '<stop stop-color="white" stop-opacity="0"/><stop offset=".5" stop-color="white" stop-opacity=".32"/>'
        '<stop offset="1" stop-color="white" stop-opacity="0"/></linearGradient>'
        '<clipPath id="header"><rect x="5" y="5" width="410" height="37" rx="8"/></clipPath>'
        '<clipPath id="pane"><rect x="4" y="4" width="412" height="196" rx="11"/></clipPath>'
        '</defs>'
        '<style>text{font-family:Segoe UI,Tahoma,Arial,sans-serif;fill:#123e50;font-size:14px}'
        '.title{font-size:20px;font-weight:700;fill:#fff}.small{font-size:12px;fill:#28586a}'
        '.value{font-weight:700}.total{font-size:25px;font-weight:700}'
        '.gleam,.bar-cover{display:none}'
        f'{MOTION_STYLE}</style>',
        '<rect x="1" y="1" width="418" height="202" rx="14" fill="url(#glass)" stroke="#4b8d9f"/>',
        '<g clip-path="url(#pane)">'
        '<path d="M-10 43H340L134 204H-10z" fill="url(#reflection)" opacity=".55"/>'
        '<path d="M80 203Q250 199 335 144T430 91V204z" fill="#40b8b1" opacity=".13"/>'
        '<path d="M80 203Q250 199 335 144T430 91" fill="none" stroke="#fff" opacity=".53"/>'
        '</g>',
        '<rect x="2.5" y="2.5" width="415" height="199" rx="12" fill="none" stroke="url(#rim)" stroke-width="3"/>',
        '<rect x="4.5" y="4.5" width="411" height="195" rx="10" fill="none" stroke="#fff" stroke-opacity=".8"/>',
        '<rect x="5" y="5" width="410" height="37" rx="8" fill="url(#chrome)"/>',
        '<g clip-path="url(#header)"><path d="M5 5h410v7Q285 16 205 22T5 25z" fill="url(#reflection)"/>'
        '<path class="gleam" d="M-110 42l20-37h85l-20 37z" fill="url(#gleam)"/></g>',
        '<path d="M15 7h390" fill="none" stroke="#fff" opacity=".75"/>',
        f'<text x="22" y="32" class="title">{escape(title)}</text>',
        f'<text x="22" y="62" class="small">{escape(subtitle)}</text>',
        *elements, '</svg>', '',
    ])


def stats_card(repos, commits, pulls, issues):
    rows = [
        ("Commits indexados", commits, "M1 8h4m6 0h4 M11 8a3 3 0 1 1-6 0 3 3 0 1 1 6 0"),
        ("Pull requests", pulls, "M4 4v8m5-8h1a3 3 0 0 1 3 3v5m-2-10L9 4l2 2 M4 12a1.4 1.4 0 1 0 .1 0 M4 2a1.4 1.4 0 1 0 .1 0"),
        ("Issues abertas", issues, "M15 8A7 7 0 1 1 1 8a7 7 0 1 1 14 0 M8 5v3m0 3v.1"),
        ("Estrelas recebidas", repos["stars"], "m8 1 2.1 4.4 4.9.7-3.5 3.5.8 4.9L8 12.2l-4.3 2.3.8-4.9L1 6.1l4.9-.7Z"),
    ]
    elements = []
    for index, (label, value, path) in enumerate(rows):
        y = 87 + 30 * index
        elements.extend([
            f'<path transform="translate(22 {y - 13})" d="{path}" fill="none" stroke="#137995" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>',
            f'<text x="48" y="{y}">{label}</text>',
            f'<text x="228" y="{y}" class="value" text-anchor="end">{value:,}</text>'.replace(",", "."),
        ])
    total = repos["repos"]
    public = total - repos["private"]
    circumference = 35 * tau
    private_arc = circumference * repos["private"] / total
    elements.extend([
        '<defs><radialGradient id="lens" cx=".38" cy=".25" r=".82">'
        '<stop stop-color="#fff"/><stop offset=".56" stop-color="#cdf0ee"/>'
        '<stop offset=".86" stop-color="#85c8d3"/><stop offset="1" stop-color="#3f93a9"/></radialGradient></defs>',
        '<circle cx="331" cy="111" r="40" fill="#186e7d" opacity=".2"/>',
        '<circle cx="331" cy="109" r="39" fill="url(#lens)" stroke="url(#rim)" stroke-width="2"/>',
        '<circle cx="331" cy="109" r="35" fill="none" stroke="#2586bd" stroke-width="6"/>',
        f'<circle cx="331" cy="109" r="35" fill="none" stroke="#629e22" stroke-width="6" stroke-dasharray="{private_arc:.4f} {circumference:.4f}" transform="rotate(-90 331 109)"/>',
        '<ellipse cx="331" cy="91" rx="25" ry="12" fill="url(#reflection)"/>',
        '<path d="M311 130q18 14 37 0" stroke="#efffff" stroke-width="2" opacity=".66" fill="none"/>',
        f'<text x="331" y="111" text-anchor="middle" class="total">{total}</text>',
        '<text x="331" y="127" text-anchor="middle" class="small">repos</text>',
        f'<circle cx="296" cy="162" r="4" fill="#629e22"/><text x="307" y="166" class="small">{repos["private"]} privados</text>',
        f'<circle cx="296" cy="180" r="4" fill="#2586bd"/><text x="307" y="184" class="small">{public} públicos</text>',
    ])
    return card("Estatísticas do GitHub", "Histórico público e privado", elements)


def languages_card(sizes, colors):
    ranked = sorted(sizes.items(), key=lambda item: (-item[1], item[0]))
    visible = ranked[:5]
    if len(ranked) > 5:
        visible.append(("Outras", sum(size for _, size in ranked[5:])))
    total = sum(sizes.values())
    if not total:
        return card("Linguagens mais usadas", "Repositórios próprios, exceto forks", [
            '<text x="22" y="106">Nenhum byte de linguagem identificado.</text>'
        ])
    elements = ['<defs><clipPath id="bar"><rect x="22" y="74" width="376" height="13" rx="6.5"/></clipPath></defs>',
                '<rect x="21" y="73" width="378" height="15" rx="7.5" fill="#587e91" stroke="url(#rim)" stroke-width="2"/>']
    offset = 22
    for index, (name, size) in enumerate(visible):
        share = size / total
        width = 376 * share
        color = colors.get(name, "#98a6b5")
        x = 22 + 195 * (index % 2)
        y = 117 + 30 * (index // 2)
        percent = f"{share:.1%}".replace(".", ",")
        label = escape(name if len(name) <= 15 else name[:14] + "…")
        elements.extend([
            f'<rect x="{offset:.3f}" y="74" width="{width:.3f}" height="13" fill="{color}" clip-path="url(#bar)"/>',
            f'<circle cx="{x + 5}" cy="{y - 5}" r="5" fill="{color}"/>',
            f'<text x="{x + 18}" y="{y}"><title>{escape(name)}</title>{label}</text>',
            f'<text x="{x + 178}" y="{y}" class="small" text-anchor="end">{percent}</text>',
        ])
        offset += width
    elements.append('<g clip-path="url(#bar)"><rect x="22" y="74" width="376" height="7" fill="url(#reflection)"/>'
                    '<path d="M25 86h370" fill="none" stroke="#193f54" opacity=".28"/></g>')
    elements.append('<g clip-path="url(#bar)"><rect class="bar-cover" x="22" y="74" width="376" height="13" fill="#d7edf3"/></g>')
    return card("Linguagens mais usadas", "Por bytes nos repositórios próprios, exceto forks", elements)


def main():
    repos, sizes, colors = repository_totals()
    commits, pulls, issues = contribution_totals()
    stats = stats_card(repos, commits, pulls, issues)
    languages = languages_card(sizes, colors)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name, content in [("stats", stats), ("languages", languages)]:
        (OUTPUT / f"{name}-animated.svg").write_text(content, encoding="utf-8")
        (OUTPUT / f"{name}.svg").write_text(content.replace(MOTION_STYLE, ""), encoding="utf-8")
    print(f"Generated both cards. Language coverage: {repos['repos']} repositories.")


if __name__ == "__main__":
    main()
