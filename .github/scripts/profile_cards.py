"""Render aggregate profile cards from the authenticated owner's GitHub data."""

from collections import Counter
from html import escape
import json
from pathlib import Path
import subprocess


OWNER = "alexandrertav"
OUTPUT = Path(__file__).resolve().parents[2] / "profile"
PAGE = "pageInfo { hasNextPage endCursor }"
LANGUAGES = "edges { size node { name } } " + PAGE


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
                    sizes[entry["node"]["name"]] += entry["size"]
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
    return totals, sizes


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


def card(title, subtitle, rows):
    height = 74 + 23 * len(rows)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="410" height="{height}" viewBox="0 0 410 {height}" role="img">',
        f'<title>{escape(title)}</title>',
        '<style>text{font-family:system-ui,sans-serif;fill:#eff6ed}.sub{font-size:12px;fill:#b5cfc4}.row{font-size:14px}</style>',
        f'<rect width="410" height="{height}" rx="12" fill="#153c37"/>',
        f'<text x="20" y="28" font-size="19" font-weight="bold">{escape(title)}</text>',
        f'<text x="20" y="48" class="sub">{escape(subtitle)}</text>',
    ]
    for index, (label, value) in enumerate(rows):
        y = 74 + 23 * index
        parts.append(f'<text class="row" x="20" y="{y}">{escape(label)}</text>')
        parts.append(f'<text class="row" x="388" y="{y}" text-anchor="end" font-weight="bold">{escape(str(value))}</text>')
    return "\n".join([*parts, "</svg>", ""])


def main():
    repos, sizes = repository_totals()
    commits, pulls, issues = contribution_totals()
    stats = card("Estatísticas do GitHub", "Histórico disponível · público e privado", [
        ("Commits de autoria indexados", commits),
        ("Pull requests abertos", pulls),
        ("Issues abertas", issues),
        ("Estrelas recebidas", repos["stars"]),
        ("Repositórios públicos", repos["repos"] - repos["private"]),
        ("Repositórios privados", repos["private"]),
    ])
    ranked = sorted(sizes.items(), key=lambda item: (-item[1], item[0]))
    visible = ranked[:5]
    if len(ranked) > 5:
        visible.append(("Outras", sum(size for _, size in ranked[5:])))
    total = sum(sizes.values())
    percentages = [(name, f"{size / total:.1%}".replace(".", ",")) for name, size in visible]
    languages = card("Linguagens mais usadas", "Por bytes nos repositórios próprios, exceto forks", percentages)
    OUTPUT.mkdir(exist_ok=True)
    for filename, content in [("stats.svg", stats), ("languages.svg", languages)]:
        (OUTPUT / filename).write_text(content, encoding="utf-8")
    print(f"Generated both cards. Language coverage: {repos['repos']} repositories.")


if __name__ == "__main__":
    main()
