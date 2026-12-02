"""Part 6 — GraphRAG: answer by walking the knowledge graph, not by ranking chunks.

    seeds     entities/symbols named in the question  +  pages BM25 likes best
    expand    breadth-first walk up to `hops`, skipping structural edges and hub nodes
    textualize  relevant sections from reached pages plus typed facts with source evidence

Global/community summaries (Edge et al., 2024) are a stretch goal; this is the *local* variant.

    python -m kb.graph_rag "Can I use the 3D view together with map mode?"
    python -m kb.graph_rag --related "map mode"
"""
from __future__ import annotations

import argparse
import re
from collections import Counter, deque
from functools import lru_cache

from . import llm
from .flat_rag import generate
from .graph_build import canon, load
from .retriever import Retriever, get_retriever, tokenize
from .chunking import build_chunks

SKIP_RELATIONS = {"IN_SECTION", "NEXT", "MEMBER_OF"}   # structural: they connect everything to everything
HUB_DEGREE = 40                                        # do not expand *through* nodes busier than this
MAX_FACTS = 20
MAX_PAGES = 6
BROAD_MATCHES = 12


@lru_cache(maxsize=1)
def graph():
    return load()


def _label(g, n: str) -> str:
    return g.nodes[n].get("label", n)


# --------------------------------------------------------------------------- seeds
def seeds(question: str, g=None, k_pages: int = 3) -> list[str]:
    """Return seed node ids for the question, most specific first, no duplicates:
      1. every Symbol / Entity node whose canonical label occurs in the question
         (match whole words; for single-word labels require length >= 4 to avoid noise),
      2. up to `k_pages` distinct pages among the top BM25 chunks ("page:<slug>").
    """
    g = graph() if g is None else g
    query = canon(question)
    named = []
    for node, data in g.nodes(data=True):
        if data["type"] not in {"Page", "Section", "Object"}:
            label = canon(data["label"])
            if len(label) >= 4 and re.search(rf"(?<!\w){re.escape(label)}(?!\w)", query):
                named.append((node, label))
    selected = [node for node, label in sorted(named, key=lambda item: (-len(item[1]), item[0]))]
    page_seeds = dict.fromkeys(
        f"page:{hit['slug']}" for hit in _bm25_retriever().search(question, BROAD_MATCHES)
        if f"page:{hit['slug']}" in g
    )
    return selected + list(page_seeds)[:k_pages]


@lru_cache(maxsize=1)
def _bm25_retriever() -> Retriever:
    return Retriever(build_chunks(), use_embeddings=False)


# --------------------------------------------------------------------------- expand
def expand(g, start: list[str], hops: int = 2) -> tuple[set[str], list[tuple]]:
    """Breadth-first walk from the seeds over edges in BOTH directions (g.out_edges and
    g.in_edges), up to `hops` steps. Ignore edges whose relation is in SKIP_RELATIONS.
    A node with total degree > HUB_DEGREE may be reached but is not expanded further
    (seeds are always expanded). Returns (visited nodes, list of traversed edges as
    (u, v, data) tuples, each edge once)."""
    roots = dict.fromkeys(node for node in start if node in g)
    visited = set(roots)
    queue = deque((node, 0) for node in roots)
    found = {}
    while queue:
        node, depth = queue.popleft()
        if depth >= hops or (node not in roots and g.degree(node) > HUB_DEGREE):
            continue
        for neighbors in (g.out_edges, g.in_edges):
            for u, v, key, data in neighbors(node, keys=True, data=True):
                if data["relation"] in SKIP_RELATIONS:
                    continue
                found[(u, v, key)] = data
                other = v if node == u else u
                if other not in visited:
                    visited.add(other)
                    queue.append((other, depth + 1))
    return visited, [(u, v, data) for (u, v, _), data in found.items()]


# --------------------------------------------------------------------------- textualize
def _edge_score(d: dict, question_tokens: set[str], g, u, v) -> float:
    """Prefer semantic (llm) edges and edges whose endpoints share words with the question."""
    words = set(tokenize(_label(g, u) + " " + _label(g, v)))
    return {"llm": 3.0, "derived": 1.0}.get(d.get("layer"), 0.5) + len(words & question_tokens)


def textualize(g, question: str, nodes: set[str], edges: list[tuple]) -> tuple[str, list[str]]:
    """Turn the subgraph into LLM context. Returns (context text, page slugs used).

    * Facts: keep llm-layer and RELATED/LINKS_TO/MENTIONS edges, rank them with _edge_score,
      keep the top MAX_FACTS, one line each:
          Chart.layout -[REQUIRES]-> chart.load   [graph-nexus-api-chart-layout] "evidence..."
      (llm edges carry an evidence quote; other edges just the source slug).
    * Passages: rank reached pages by their best BM25 chunk, with fact citations breaking ties.
      Include up to two matching sections per selected page, ahead of the ranked graph facts.
      Format passages as "[slug] text" so generate() can cite them.
    """
    tokens = tokenize(question)
    question_words = set(tokens)
    facts = sorted(
        (edge for edge in edges if edge[2].get("layer") == "llm"
         or edge[2]["relation"] in {"RELATED", "LINKS_TO", "MENTIONS"}),
        key=lambda edge: -_edge_score(edge[2], question_words, g, edge[0], edge[1]),
    )[:MAX_FACTS]
    lines, sources = [], Counter()
    for u, v, data in facts:
        line = f"{_label(g, u)} -[{data['relation']}]-> {_label(g, v)}"
        source = data.get("source", "")
        if source and f"page:{source}" in g:
            sources[source] += 1
            line += f" [{source}]"
        if data.get("evidence"):
            line += f' "{data["evidence"]}"'
        lines.append(line)

    retriever = _bm25_retriever()
    passages = {}
    for chunk, score in zip(retriever.chunks, retriever.bm25.scores(tokens)):
        slug = chunk["slug"]
        if f"page:{slug}" in nodes:
            passages.setdefault(slug, []).append((score, chunk["text"]))
    for chunks in passages.values():
        chunks.sort(key=lambda item: -item[0])
    ordered = sorted(passages, key=lambda slug: (-passages[slug][0][0], -sources[slug], slug))[:MAX_PAGES]
    sections = []
    for slug in ordered:
        # Keep a second matching section from the same page to retain nearby caveats.
        sections.extend(f"[{slug}] {text}" for score, text in passages[slug][:2]
                        if score > 0 or text == passages[slug][0][1])
    if lines:
        sections.append("Graph facts (derived from the sources above or cited below):\n" + "\n".join(lines))
    return "\n\n".join(sections), list(dict.fromkeys([*ordered, *sources]))


# --------------------------------------------------------------------------- answer
def answer(question: str, hops: int = 2, hybrid: bool = False) -> dict:
    """GraphRAG answer. Hybrid also includes up to four globally ranked unseen chunks."""
    g = graph()
    start = seeds(question, g)
    nodes, edges = expand(g, start, hops)
    context, pages = textualize(g, question, nodes, edges)
    if hybrid:
        extra = [c for c in get_retriever().search(question, BROAD_MATCHES)
                 if f"[{c['slug']}] {c['text']}" not in context][:4]
        if extra:
            context = "\n\n".join([*(f"[{c['slug']}] {c['text']}" for c in extra), context]).strip()
        pages += list(dict.fromkeys(c["slug"] for c in extra))
    return {"answer": generate(question, context), "pages": pages, "seeds": start[:10],
            "subgraph": {"nodes": len(nodes), "edges": len(edges)},
            "context_tokens": llm.approx_tokens(context)}


def related(entity: str, g=None) -> list[str]:
    """Every semantic (llm-layer) edge touching an entity, for exploration in class."""
    g = g or graph()
    key = canon(entity)
    nodes = [n for n, d in g.nodes(data=True) if canon(d.get("label", "")) == key]
    out = []
    for n in nodes:
        for u, v, d in list(g.out_edges(n, data=True)) + list(g.in_edges(n, data=True)):
            if d.get("layer") == "llm":
                out.append(f"{_label(g, u)} -[{d['relation']}]-> {_label(g, v)}  [{d['source']}]")
    return sorted(set(out))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("question", nargs="*")
    ap.add_argument("--related")
    ap.add_argument("--hybrid", action="store_true")
    args = ap.parse_args()
    if args.related:
        print("\n".join(related(args.related)) or "(no semantic edges: did you build with the LLM layer?)")
    else:
        q = " ".join(args.question) or "Can I use the 3D view together with map mode?"
        out = answer(q, hybrid=args.hybrid)
        print(out["answer"], "\n\npages:", ", ".join(out["pages"]))
        print("seeds:", out["seeds"], "| subgraph:", out["subgraph"])
