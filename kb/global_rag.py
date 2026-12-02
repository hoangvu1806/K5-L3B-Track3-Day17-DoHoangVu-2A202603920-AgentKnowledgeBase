"""Bonus: answer global queries from summaries of Louvain page communities."""
from __future__ import annotations

import json
import re
from collections import defaultdict
from functools import lru_cache
from itertools import combinations

import networkx as nx

from . import config, llm
from .compile_wiki import _save_index_cost
from .crawl import load_pages
from .flat_rag import generate
from .graph_build import load

SUMMARY_SYSTEM = """Summarize a community of Graph Nexus SDK documentation pages for later QA.
Use only the excerpts and graph facts supplied. Group related information by feature.
Preserve exact API names, lists, defaults, exceptions and limitations; name any disagreements.
Write concise markdown bullets and cite every claim with the original [page-slug].
Use a separate bracketed citation for each source."""


def communities(graph: nx.MultiDiGraph) -> list[list[str]]:
    projection = nx.Graph()
    sections = defaultdict(list)
    for node, data in graph.nodes(data=True):
        if data["type"] == "Page":
            projection.add_node(node)
            sections[data["section"]].append(node)

    # Weak section affinity gives otherwise isolated pages a chance to join related pages.
    for nodes in sections.values():
        for u, v in combinations(nodes, 2):
            projection.add_edge(u, v, weight=0.25)
    for u, v, data in graph.edges(data=True):
        if u != v and u in projection and v in projection and data["relation"] in {"LINKS_TO", "RELATED"}:
            weight = projection.get_edge_data(u, v, {}).get("weight", 0)
            projection.add_edge(u, v, weight=weight + data.get("weight", 1))

    if not projection.number_of_edges():
        return [[node.removeprefix("page:")] for node in sorted(projection)]
    groups = nx.community.louvain_communities(projection, weight="weight", seed=17)
    return sorted(sorted(node.removeprefix("page:") for node in group) for group in groups)


def build() -> dict:
    graph = load()
    pages = {page["slug"]: page for page in load_pages()}
    facts = defaultdict(list)
    for u, v, data in graph.edges(data=True):
        if data["layer"] == "llm":
            facts[data["source"]].append(
                f'{graph.nodes[u]["label"]} {data["relation"]} {graph.nodes[v]["label"]}'
                f' — "{data["evidence"]}"'
            )
    groups = communities(graph)

    def summarize(group):
        blocks = []
        for slug in group:
            page = pages[slug]
            excerpts = page["markdown"][:3200]
            relations = "\n".join(f"- {fact}" for fact in facts[slug])
            blocks.append(f"[{slug}] {page['title']}\n{excerpts}\nGraph facts:\n{relations}")
        prompt = "\n\n".join(blocks)
        text = llm.chat(prompt, system=SUMMARY_SYSTEM, tier="strong", max_tokens=5000).strip()
        if not text:
            text = llm.chat(prompt, system=SUMMARY_SYSTEM, tier="strong", max_tokens=8192).strip()
        if not text:
            raise RuntimeError(f"The model returned no summary for the community starting with {group[0]}")
        return {"pages": group, "summary": text}

    llm.reset_usage()
    summaries = llm.pmap(summarize, groups)
    usage = llm.reset_usage()
    path = config.OUT / "community_summaries.json"
    path.write_text(json.dumps(summaries, ensure_ascii=False, indent=2), encoding="utf-8")
    _summaries.cache_clear()
    stats = {
        "communities": len(groups), "pages": sum(map(len, groups)), "calls": usage.calls,
        "input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens,
        "llm_seconds": round(usage.seconds, 1), "cost_usd": round(usage.cost_usd(), 4),
    }
    _save_index_cost("global", stats)
    return stats


@lru_cache(maxsize=1)
def _summaries() -> list[dict]:
    path = config.OUT / "community_summaries.json"
    if not path.exists():
        raise FileNotFoundError("Build community summaries with python -m kb.global_rag first")
    return json.loads(path.read_text(encoding="utf-8"))


def answer(question: str) -> dict:
    summaries = _summaries()
    context = "\n\n".join(f"Community {i}\n{row['summary']}" for i, row in enumerate(summaries, 1))
    pages = {slug for summary in summaries for slug in summary["pages"]}
    citations = re.findall(r"\[([a-z0-9-]+)\]", context)
    return {"answer": generate(question, context), "pages": list(dict.fromkeys(s for s in citations if s in pages)),
            "context_tokens": llm.approx_tokens(context)}


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))
