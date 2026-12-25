"""colabgram.graph: graphs, traversals, Dijkstra, A*, git DAG, CAP and the hash ring,
plus their Computer Science templates — v0.5.1 T2 (S1, S2, S3). Fast, no video."""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pytest
import yaml
from typer.testing import CliRunner

from colabgram import ScriptError, Video
from colabgram.cli import app
from colabgram.library import get_topic
from colabgram.primitives import PRIMITIVES, normalize_scene
from colabgram.script import normalize_script, serialize_script

runner = CliRunner()
ROOT = Path(__file__).resolve().parents[1]
NAMES = ("graph", "graph_traversal", "graph_dijkstra", "graph_astar", "graph_git", "graph_cap",
         "graph_ring")
TOPICS = ("graph_traversal", "dijkstra", "a_star", "git_internals", "cap_theorem",
          "consistent_hashing")
EIGHT = ["A-B", "A-C", "B-D", "B-E", "C-F", "C-G", "E-H", "F-H"]
SIX = ["A-B:4", "A-C:2", "C-B:1", "B-D:5", "C-D:8", "C-E:10", "D-E:2", "D-F:6", "E-F:2"]


# -- registration ----------------------------------------------------------------------
def test_graph_primitives_are_registered_listed_and_prefixed():
    assert set(NAMES) <= set(PRIMITIVES)
    from colabgram.graph.spec import PRIMITIVES as OWN

    assert all(p.name == "graph" or p.name.startswith("graph_") for p in OWN)
    result = runner.invoke(app, ["primitives"])
    assert result.exit_code == 0
    for name in NAMES:
        assert f"\n{name} " in "\n" + result.output


# -- shorthand and defaults --------------------------------------------------------------
@pytest.mark.parametrize(
    ("raw", "params"),
    [
        ({"graph": ["A-B", "B-C:3"]},
         {"edges": ["A-B", "B-C:3"], "nodes": None, "directed": False, "caption": None}),
        ({"graph_traversal": EIGHT},
         {"edges": EIGHT, "nodes": None, "start": None, "mode": "bfs", "caption": None}),
        ({"graph_dijkstra": SIX},
         {"edges": SIX, "nodes": None, "start": None, "directed": True, "caption": None}),
        ({"graph_astar": None},
         {"rows": 6, "cols": 8, "walls": [], "start": [0, 0], "goal": None, "compare": True,
          "caption": None}),
        ({"graph_git": ["commit"]}, {"steps": ["commit"], "caption": None}),
        ({"graph_cap": "cp"}, {"choice": "cp", "nodes": ["N1", "N2", "N3"], "caption": None}),
        ({"graph_ring": ["A:30", "B:150"]},
         {"servers": ["A:30", "B:150"], "keys": [], "add": None, "remove": None, "caption": None}),
    ],
)
def test_shorthand_and_defaults(raw, params):
    kind = next(iter(raw))
    assert normalize_scene(0, raw) == {"type": kind, "params": params}


def test_values_are_normalized_to_canonical_text():
    params = normalize_scene(0, {"graph": [" A - B : 4 ", "B-C"]})["params"]
    assert params["edges"] == ["A-B:4", "B-C"]
    params = normalize_scene(0, {"graph_git": ["branch   feature", "commit"]})["params"]
    assert params["steps"] == ["branch feature", "commit"]
    params = normalize_scene(0, {"graph_ring": {"servers": [" A : 30", "B:150"], "keys": ["k1: 5"]}})
    assert params["params"]["servers"] == ["A:30", "B:150"]
    assert params["params"]["keys"] == ["k1:5"]


def test_bounds_are_accepted():
    assert normalize_scene(0, {"graph_astar": {"rows": 3, "cols": 3}})["params"]["rows"] == 3
    assert normalize_scene(0, {"graph_astar": {"rows": 7, "cols": 10}})["params"]["cols"] == 10
    edges = [f"N{i}-N{i + 1}:99" for i in range(9)]
    assert normalize_scene(0, {"graph_dijkstra": edges})["params"]["edges"] == edges
    steps = ["commit"] * 6
    assert normalize_scene(0, {"graph_git": steps})["params"]["steps"] == steps


# -- validation: every invalid parameter names the scene ---------------------------------------
G, T, D, A = ("scene 1 (graph): ", "scene 1 (graph_traversal): ", "scene 1 (graph_dijkstra): ",
              "scene 1 (graph_astar): ")
GIT, CAP, R = "scene 1 (graph_git): ", "scene 1 (graph_cap): ", "scene 1 (graph_ring): "
EDGES = "parameter 'edges' must be a list of 1 to 16 edges like 'A-B' or 'A-B:4'"
NODES = "parameter 'nodes' must be a list of 2 to 10 distinct names of 1 to 3 letters or digits"
CELL = "must be a cell [row, column] of two integers >= 0"
SERVERS = "parameter 'servers' must be a list of 2 to 12 positions like 'A:40' (name:degrees 0-359)"
KEYS = "parameter 'keys' must be a list of 1 to 12 keys like 'k1:15' (name:degrees 0-359)"
WALLED = {"rows": 3, "cols": 3, "walls": [[0, 1], [1, 1], [2, 1]]}


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ({"graph": None}, G + "missing required parameter 'edges'"),
        ({"graph": []}, G + EDGES),
        ({"graph": "A-B"}, G + EDGES),
        ({"graph": [f"A-N{i}" for i in range(17)]}, G + EDGES),
        ({"graph": ["A_B"]}, G + "parameter 'edges' has 'A_B', which is not an edge like 'A-B' or 'A-B:4'"),
        ({"graph": ["ABCD-B"]}, G + "parameter 'edges' has 'ABCD-B', which is not an edge like 'A-B' or 'A-B:4'"),
        ({"graph": ["A-B:0"]}, G + "parameter 'edges' has 'A-B:0': weights must be between 1 and 99"),
        ({"graph": ["A-B:100"]}, G + "parameter 'edges' has 'A-B:100': weights must be between 1 and 99"),
        ({"graph": ["A-A"]}, G + "parameter 'edges' has 'A-A', which joins a node to itself"),
        ({"graph": ["A-B", "B-A"]}, G + "edge 'B-A' repeats an earlier edge"),
        ({"graph": {"edges": ["A-B"], "nodes": ["A", "C"]}},
         G + "edge 'A-B' uses 'B', which is not in 'nodes'"),
        ({"graph": {"edges": ["A-B"], "nodes": ["A"]}}, G + NODES),
        ({"graph": {"edges": ["A-B"], "nodes": ["A", "A"]}}, G + NODES),
        ({"graph": {"edges": ["A-B"], "nodes": ["A", "B-"]}}, G + NODES),
        ({"graph": [f"A-N{i}" for i in range(10)]}, G + "the graph has 11 nodes; at most 10 fit"),
        ({"graph": {"edges": ["A-B"], "directed": "yes"}}, G + "parameter 'directed' must be true or false"),
        ({"graph": {"edges": ["A-B"], "weights": True}},
         G + "unknown parameter 'weights'; valid: edges, nodes, directed, caption"),
        ({"graph_traversal": {"edges": EIGHT, "start": "Z"}}, T + "'start' 'Z' is not a node of the graph"),
        ({"graph_traversal": {"edges": EIGHT, "start": 1}},
         T + "parameter 'start' must be a node name of 1 to 3 letters or digits"),
        ({"graph_traversal": {"edges": EIGHT, "mode": "ids"}}, T + "parameter 'mode' must be one of: bfs, dfs"),
        ({"graph_dijkstra": ["A-B:4", "B-C"]}, D + "edge 'B-C' needs a weight, e.g. 'B-C:4'"),
        ({"graph_dijkstra": ["A-B:4", "B-A:3"]}, None),  # directed: both ways are allowed
        ({"graph_dijkstra": {"edges": ["A-B:4", "B-A:3"], "directed": False}},
         D + "edge 'B-A:3' repeats an earlier edge"),
        ({"graph_astar": {"rows": 2}}, A + "parameter 'rows' must be an integer between 3 and 7"),
        ({"graph_astar": {"rows": 8}}, A + "parameter 'rows' must be an integer between 3 and 7"),
        ({"graph_astar": {"cols": 11}}, A + "parameter 'cols' must be an integer between 3 and 10"),
        ({"graph_astar": {"cols": 4.0}}, A + "parameter 'cols' must be an integer between 3 and 10"),
        ({"graph_astar": {"start": [0]}}, A + "parameter 'start' " + CELL),
        ({"graph_astar": {"goal": [1, -1]}}, A + "parameter 'goal' " + CELL),
        ({"graph_astar": {"walls": [[1, True]]}},
         A + "parameter 'walls' must be a list of cells [row, column] of two integers >= 0"),
        ({"graph_astar": {"walls": [[6, 0]]}}, A + "wall [6, 0] is outside the 6 x 8 grid"),
        ({"graph_astar": {"walls": [[1, 1], [1, 1]]}}, A + "wall [1, 1] repeats"),
        ({"graph_astar": {"start": [0, 8]}}, A + "'start' [0, 8] is outside the 6 x 8 grid"),
        ({"graph_astar": {"walls": [[5, 7]]}}, A + "'goal' [5, 7] is a wall"),
        ({"graph_astar": {"goal": [0, 0]}}, A + "'start' and 'goal' must be different cells"),
        ({"graph_astar": WALLED}, A + "no path from 'start' to 'goal' around the walls"),
        ({"graph_git": None}, GIT + "missing required parameter 'steps'"),
        ({"graph_git": []}, GIT + "parameter 'steps' must be a list of 1 to 12 git steps"),
        ({"graph_git": ["commit"] * 13}, GIT + "parameter 'steps' must be a list of 1 to 12 git steps"),
        ({"graph_git": ["push"]}, GIT + "parameter 'steps' has 'push', which is not one of: "
         "commit, branch <name>, checkout <name>, merge <name>, rebase <name>"),
        ({"graph_git": ["branch Feature"]}, GIT + "parameter 'steps' has 'branch Feature', which is not "
         "one of: commit, branch <name>, checkout <name>, merge <name>, rebase <name>"),
        ({"graph_git": ["checkout dev"]}, GIT + "step 1: no branch 'dev'"),
        ({"graph_git": ["branch main"]}, GIT + "step 1: branch 'main' already exists"),
        ({"graph_git": ["branch a", "branch b"]}, GIT + "step 2: at most 2 branches fit"),
        ({"graph_git": ["checkout main"]}, GIT + "step 1: already on 'main'"),
        ({"graph_git": ["merge main"]}, GIT + "step 1: cannot merge 'main' into itself"),
        ({"graph_git": ["branch f", "merge f"]}, GIT + "step 2: 'f' is already merged into 'main'"),
        ({"graph_git": ["rebase main"]}, GIT + "step 1: cannot rebase 'main' onto itself"),
        ({"graph_git": ["branch f", "rebase f"]}, GIT + "step 2: 'main' has nothing to rebase onto 'f'"),
        ({"graph_git": ["branch f", "checkout f", "commit", "checkout main", "commit",
                        "checkout f", "merge main", "rebase main"]},
         GIT + "step 8: cannot rebase merge commits"),
        ({"graph_git": ["commit"] * 7}, GIT + "the history has 8 commits; at most 7 fit"),
        ({"graph_cap": None}, CAP + "missing required parameter 'choice'"),
        ({"graph_cap": "ca"}, CAP + "parameter 'choice' must be one of: cp, ap"),
        ({"graph_cap": {"choice": "cp", "nodes": ["a", "b"]}},
         CAP + "parameter 'nodes' must be a list of 3 distinct names of 1 to 3 letters or digits"),
        ({"graph_ring": None}, R + "missing required parameter 'servers'"),
        ({"graph_ring": ["A:30"]}, R + SERVERS),
        ({"graph_ring": ["A:30", "B:360"]}, R + SERVERS),
        ({"graph_ring": ["A:30", "B"]}, R + SERVERS),
        ({"graph_ring": ["A:0", "B:60", "C:120", "D:180", "E:240", "F:300"]},
         R + "parameter 'servers' has 6 servers; at most 5 fit"),
        ({"graph_ring": {"servers": ["A:0", "B:180"], "keys": ["k:400"]}}, R + KEYS),
        ({"graph_ring": {"servers": ["A:0", "B:180"], "keys": ["k:10", "k:90"]}},
         R + "parameter 'keys' has key 'k' twice"),
        ({"graph_ring": {"servers": ["A:0", "B:180"], "add": "C"}},
         R + "parameter 'add' must be a position like 'D:250' (name:degrees 0-359)"),
        ({"graph_ring": {"servers": ["A:0", "B:180"], "add": "C:90", "remove": "A"}},
         R + "use 'add' or 'remove', not both"),
        ({"graph_ring": {"servers": ["A:0", "B:180"], "remove": "Z"}}, R + "'remove' 'Z' is not a server"),
        ({"graph_ring": {"servers": ["A:0", "A:180"], "remove": "A"}}, R + "'remove' would leave no server"),
        ({"graph_ring": {"servers": ["A:0", "B:60", "C:120", "D:180", "E:240"], "add": "F:300"}},
         R + "at most 5 servers fit"),
        ({"graph_ring": ["A:350", "B:5"]}, R + "servers 'A:350' and 'B:5' are 15 degrees apart; keep at least 20"),
        ({"graph_ring": {"servers": ["A:0", "B:180"], "add": "C:190"}},
         R + "servers 'B:180' and 'C:190' are 10 degrees apart; keep at least 20"),
        ({"graph_ring": {"servers": ["A:0", "B:180"], "keys": ["k1:10", "k2:25"]}},
         R + "keys 'k1:10' and 'k2:25' are 15 degrees apart; keep at least 20"),
    ],
)
def test_invalid_graph_params(raw, message):
    if message is None:  # a directed graph may hold both A-B and B-A
        assert normalize_scene(0, raw)["params"]["edges"] == ["A-B:4", "B-A:3"]
        return
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    assert str(exc.value) == message


def test_clg_check_reports_graph_error_and_leaves_nothing(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("scenes:\n  - graph_git: [commit, 'checkout dev']\n", encoding="utf-8")
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr == "error: scene 1 (graph_git): step 2: no branch 'dev'\n"


def test_rejected_api_call_leaves_video_unchanged():
    v = Video()
    v.graph(["A-B"])
    with pytest.raises(ScriptError, match=r"^scene 2 \(graph_dijkstra\): edge 'A-B' needs a weight"):
        v.graph_dijkstra(["A-B"])
    assert v.to_dict()["scenes"] == [{"graph": {"edges": ["A-B"]}}]


# -- round trips -------------------------------------------------------------------------
SCRIPT = {
    "theme": "cyber",
    "format": "vertical",
    "scenes": [
        {"graph": {"edges": ["A-B:3", "B-C"], "directed": True, "caption": "c"}},
        {"graph_traversal": {"edges": EIGHT, "mode": "dfs", "start": "B"}, "say": "Profundidad."},
        {"graph_dijkstra": {"edges": SIX, "nodes": ["A", "B", "C", "D", "E", "F"]}},
        {"graph_astar": {"rows": 5, "cols": 7, "walls": [[1, 3], [2, 3]], "goal": [4, 6],
                         "compare": False}},
        {"graph_git": {"steps": ["branch dev", "checkout dev", "commit"]}},
        {"graph_cap": {"choice": "ap", "nodes": ["X", "Y", "Z"]}},
        {"graph_ring": {"servers": ["A:30", "B:150"], "keys": ["k1:10"], "add": "C:270"}},
    ],
}


def test_round_trip_to_dict_from_dict_and_yaml(tmp_path):
    v = Video.from_dict(SCRIPT)
    assert v.to_dict() == SCRIPT
    path = tmp_path / "g.yaml"
    path.write_text(v.to_yaml(), encoding="utf-8")
    assert Video.from_yaml(path).to_dict() == SCRIPT


# -- manim-free structure the renderer draws ---------------------------------------------------
def test_layers_follow_breadth_first_depth():
    from colabgram.graph.spec import graph_layers, graph_nodes

    nodes = graph_nodes(None, EIGHT)
    assert nodes == ["A", "B", "C", "D", "E", "F", "G", "H"]
    assert graph_layers(nodes, EIGHT, "A") == [["A"], ["B", "C"], ["D", "E", "F", "G"], ["H"]]
    assert graph_layers(["A", "B", "C", "Z"], ["A-B", "B-C"]) == [["A"], ["B"], ["C"], ["Z"]]


def test_bfs_uses_a_queue_and_dfs_a_stack():
    from colabgram.graph.spec import bfs_steps, dfs_steps, visit_order

    nodes = list("ABCDEFGH")
    assert visit_order(nodes, EIGHT, "A", "bfs") == list("ABCDEFGH")
    assert visit_order(nodes, EIGHT, "A", "dfs") == list("ABDEHFCG")
    bfs = bfs_steps(nodes, EIGHT, "A")
    assert bfs[0] == {"visit": "A", "added": ["B", "C"], "queue": ["B", "C"]}
    assert bfs[2]["queue"] == ["D", "E", "F", "G"]
    dfs = dfs_steps(nodes, EIGHT, "A")
    assert dfs[3] == {"kind": "back", "node": "D", "parent": None, "stack": ["A", "B"]}
    assert dfs[-1]["stack"] == []


def test_dijkstra_distances_heap_and_tree_are_plain_ints():
    from colabgram.graph.spec import dijkstra_steps

    steps, parent = dijkstra_steps(list("ABCDEF"), SIX, "A", directed=True)
    assert [s["pop"] for s in steps] == list("ACBDEF")
    assert steps[-1]["dists"] == {"A": 0, "B": 3, "C": 2, "D": 8, "E": 10, "F": 12}
    assert steps[0]["heap"] == [(2, "C"), (4, "B")]
    assert steps[1]["heap"] == [(3, "B"), (10, "D"), (12, "E")]
    assert parent == {"B": "C", "C": "A", "D": "B", "E": "D", "F": "E"}
    for s in steps:
        assert all(type(d) is int for d in s["dists"].values() if d is not None)
        assert all(type(d) is int for d, _ in s["heap"])


def test_astar_finds_the_shortest_path_with_fewer_cells_than_bfs():
    from colabgram.graph.spec import astar, bfs_explored

    walls = [[1, 3], [2, 3], [3, 3], [4, 3]]
    steps, path = astar(6, 8, walls, [2, 0], [2, 7])
    assert path[0] == (2, 0) and path[-1] == (2, 7)
    assert len(path) - 1 == 11  # around the wall's bottom end
    assert steps[0] == {"cell": (2, 0), "g": 0, "h": 7,
                        "opened": [((1, 0), 1, 8), ((2, 1), 1, 6), ((3, 0), 1, 8)]}
    assert all(type(v) is int for s in steps for v in (s["g"], s["h"]))
    assert len(steps) < bfs_explored(6, 8, walls, [2, 0], [2, 7])


def test_git_history_commits_branches_merges_and_rebases():
    from colabgram.graph.spec import git_history

    commits, frames = git_history(["commit", "branch feature", "checkout feature", "commit",
                                   "checkout main", "commit", "merge feature"])
    assert len(commits) == 5 and len({c["hash"] for c in commits}) == 5
    assert all(re.fullmatch(r"[0-9a-f]{4}", c["hash"]) for c in commits)
    assert [c["lane"] for c in commits] == [0, 0, 1, 0, 0]
    assert commits[4]["parents"] == (3, 2)
    assert frames[-1]["tips"] == {"main": 4, "feature": 2} and frames[-1]["head"] == "main"
    commits, frames = git_history(["branch feature", "checkout feature", "commit", "commit",
                                   "checkout main", "commit", "checkout feature", "rebase main"])
    assert [c["replays"] for c in commits] == [None, None, None, None, 1, 2]
    assert commits[4]["parents"] == (3,) and commits[5]["parents"] == (4,)
    assert frames[-1]["dropped"] == {1, 2} and frames[-1]["new"] == [4, 5]


def test_ring_assigns_clockwise_and_moves_few_keys():
    from colabgram.graph.spec import ring_after, ring_assign, ring_loads

    servers, keys = ["A:30", "B:150", "C:270"], ["k1:10", "k2:100", "k3:200", "k4:300"]
    assert ring_assign(servers, keys) == {"k1": "A", "k2": "B", "k3": "C", "k4": "A"}
    after = ring_after(servers, "D:220", None)
    assert ring_assign(after, keys) == {"k1": "A", "k2": "B", "k3": "D", "k4": "A"}
    assert ring_loads(after, keys) == {"A": 2, "B": 1, "C": 0, "D": 1}
    assert ring_assign(ring_after(servers, None, "B"), keys)["k2"] == "C"
    assert all(type(n) is int for n in ring_loads(servers, keys).values())


# -- templates (S1, S2, S3): reference content, Spanish narration on every scene ------------------------
SLUGS = {
    "graph_traversal": ("high_school", "cs_high_school_graph_traversal_bfs_vs_dfs_graph_traversal"),
    "dijkstra": ("software_engineer",
                 "cs_software_engineer_dijkstras_algorithm_dijkstra_s_shortest_path"),
    "a_star": ("software_engineer", "cs_software_engineer_a_star_pathfinding_a_pathfinding"),
    "git_internals": ("software_engineer", "cs_software_engineer_git_internals_git_internals_dag_of_commits"),
    "cap_theorem": ("software_engineer", "cs_software_engineer_cap_theorem_cap_theorem"),
    "consistent_hashing": ("software_engineer", "cs_software_engineer_consistent_hashing_consistent_hashing"),
}


@pytest.mark.parametrize("topic_id", TOPICS)
def test_template_is_narrated_cs_and_checks(topic_id, tmp_path):
    topic = get_topic(topic_id)
    assert (topic.category, topic.level, topic.source) == ("cs", *SLUGS[topic_id])
    script = topic.script
    assert script["theme"] in ("aurora", "cyber")
    assert script["voice"]["engine"] == "edge"
    assert script["music"] is not None
    assert all(scene.get("say") for scene in script["scenes"])
    assert any(scene["type"].startswith("graph") for scene in script["scenes"])
    assert normalize_script(serialize_script(script)) == script
    path = tmp_path / f"{topic_id}.yaml"
    assert runner.invoke(app, ["library", "new", topic_id, str(path)]).exit_code == 0
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 0, result.output


def test_templates_alternate_the_two_library_themes():
    themes = [get_topic(t).script["theme"] for t in TOPICS]
    assert {"aurora", "cyber"} == set(themes)


def _scenes(topic_id, kind):
    return [s["params"] for s in get_topic(topic_id).script["scenes"] if s["type"] == kind]


def test_templates_show_the_reference_content():
    from colabgram.graph.spec import git_history, graph_nodes, parse_edge

    trav = _scenes("graph_traversal", "graph_traversal")
    assert {p["mode"] for p in trav} == {"bfs", "dfs"}
    assert all(len(graph_nodes(p["nodes"], p["edges"])) == 8 for p in trav)
    (dij,) = _scenes("dijkstra", "graph_dijkstra")
    assert dij["directed"] and len(graph_nodes(dij["nodes"], dij["edges"])) == 6
    (star,) = _scenes("a_star", "graph_astar")
    assert star["walls"] and star["compare"]
    kinds = {s.split()[0] for p in _scenes("git_internals", "graph_git") for s in p["steps"]}
    assert {"commit", "branch", "merge", "rebase"} <= kinds
    for p in _scenes("git_internals", "graph_git"):
        git_history(p["steps"])
    assert {p["choice"] for p in _scenes("cap_theorem", "graph_cap")} == {"cp", "ap"}
    rings = _scenes("consistent_hashing", "graph_ring")
    assert any(p["add"] for p in rings) and any(p["remove"] for p in rings)
    assert any(len({s.split(":")[0] for s in p["servers"]}) < len(p["servers"]) for p in rings)
    assert all(parse_edge(e)[2] for e in dij["edges"])


def test_template_equations_parse_with_mathtext():
    from matplotlib.mathtext import MathTextParser

    from colabgram.graph.handlers import astar_texts

    parser = MathTextParser("path")
    texts = []
    for topic_id in TOPICS:
        for scene in get_topic(topic_id).script["scenes"]:
            if scene["type"] == "equation":
                texts.append(scene["params"]["tex"])
            elif scene["type"] == "graph_astar":
                texts.extend(astar_texts(scene["params"]))
    assert len(texts) > 2
    for tex in texts:
        parser.parse(f"${tex}$")


# -- handlers: layout, readability, overlaps (bounding boxes) --------------------------------------
FRAMES = {"landscape": (8 * 16 / 9, 8.0), "vertical": (8.0, 8 * 16 / 9), "square": (8.0, 8.0)}


def _template_scenes():
    out = []
    for t in TOPICS:
        try:  # a missing template fails in test_template_is_narrated_cs_and_checks
            out += [(t, s) for s in get_topic(t).script["scenes"] if s["type"] in NAMES]
        except ScriptError:
            pass
    return out


TEMPLATE_SCENES = _template_scenes()
IDS = [f"{t}-{i}" for i, (t, _) in enumerate(TEMPLATE_SCENES)]
EXTRA = [
    ("graph", {"edges": ["A-B:3", "B-C:12", "A-C:5", "C-D", "A-D"], "directed": True,
               "caption": "Un grafo dirigido con pesos"}),
    ("graph_traversal", {"edges": EIGHT, "mode": "dfs", "start": "H"}),
    ("graph_astar", {"rows": 7, "cols": 10, "walls": [[3, c] for c in range(1, 9)]}),
    ("graph_ring", {"servers": ["A:0", "B:90"], "keys": ["k1:45"], "remove": "B"}),
]


def _run(kind, params, fmt, layout_director, theme="aurora"):
    from manim import tempconfig

    from colabgram.handlers import HANDLERS

    w, h = FRAMES[fmt]
    with tempconfig({"frame_width": w, "frame_height": h}):
        d = layout_director({**normalize_script({"theme": theme, "scenes": [{"wait": 1}]}),
                             "format": fmt})
        HANDLERS[kind](d, **params)
    return d


@pytest.mark.parametrize("fmt", ["vertical", "square"])  # landscape: the tests below
@pytest.mark.parametrize(("topic", "scene"), TEMPLATE_SCENES, ids=IDS)
def test_template_scene_fits_the_frame(topic, scene, fmt, layout_director):
    d = _run(scene["type"], scene["params"], fmt, layout_director, get_topic(topic).script["theme"])
    w, h = FRAMES[fmt]
    stage = d.stage
    assert stage.get_left()[0] >= -w / 2 - 1e-6 and stage.get_right()[0] <= w / 2 + 1e-6
    assert stage.get_bottom()[1] >= -h / 2 - 1e-6 and stage.get_top()[1] <= h / 2 + 1e-6


@pytest.mark.parametrize("theme", ["aurora", "cyber", "ink", "candy"])
@pytest.mark.parametrize(("kind", "raw"), EXTRA)
def test_other_graphs_build_in_every_theme(kind, raw, theme, layout_director):
    params = normalize_scene(0, {kind: raw})["params"]
    d = _run(kind, params, "square", layout_director, theme)
    assert d.stage is not None and d.stage.width <= 8.0 + 1e-6


def _texts(stage):
    from manim import Text

    return [m for m in stage.get_family() if isinstance(m, Text)]


@pytest.mark.parametrize(("topic", "scene"), TEMPLATE_SCENES, ids=IDS)
def test_text_stays_readable_at_480p(topic, scene, layout_director):
    """Labels keep font size 24+ after the stage fit (~14 px at 854x480), captions 28+."""
    d = _run(scene["type"], scene["params"], "landscape", layout_director)
    texts = _texts(d.stage)
    assert texts
    small = [(t.text, round(t.font_size, 1)) for t in texts if t.font_size < 23.9]
    assert not small
    assert not [t.text for t in texts if "np." in t.text or "float" in t.text]  # plain numbers
    caption = scene["params"].get("caption")
    if caption:
        cap = [t for t in texts if t.text.replace("\n", "") == "".join(caption.split())]
        assert cap and cap[0].font_size >= 27.9


def _box(m, pad=0.0):
    return (m.get_left()[0] - pad, m.get_bottom()[1] - pad, m.get_right()[0] + pad, m.get_top()[1] + pad)


def _hit(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def _named(stage, name):
    return [m for m in stage.get_family() if getattr(m, "name", "") == name]


def _inside(box, point):
    return box[0] < point[0] < box[2] and box[1] < point[1] < box[3]


@pytest.mark.parametrize("fmt", ["landscape", "vertical"])
@pytest.mark.parametrize(("topic", "scene"), TEMPLATE_SCENES, ids=IDS)
def test_labels_overlap_no_label_curve_or_node(topic, scene, fmt, layout_director):
    d = _run(scene["type"], scene["params"], fmt, layout_director)
    labels = [t for t in _texts(d.stage) if t.get_fill_opacity() > 0.05]
    boxes = [_box(t) for t in labels]
    clashes = [(labels[i].text, labels[j].text) for i in range(len(boxes))
               for j in range(i + 1, len(boxes)) if _hit(boxes[i], boxes[j])]
    assert not clashes
    nodes = _named(d.stage, "graph_node")
    chips = _named(d.stage, "graph_chip")
    for t, box in zip(labels, boxes):
        own = [n for n in nodes + chips if _inside(_box(n), t.get_center())]
        for n in nodes + chips:
            if n not in own:
                assert not _hit(box, _box(n)), (t.text, "node/chip")
    edges = _named(d.stage, "graph_edge")
    for e in edges:
        samples = [e.point_from_proportion(a) for a in np.linspace(0, 1, 80)]
        for t, box in zip(labels, boxes):
            assert not any(_inside(box, p) for p in samples), (t.text, "edge")
        for n in nodes:  # an edge never runs through a node it does not join
            c, r = n.get_center(), n.width / 2
            near = [p for p in samples if np.linalg.norm(p[:2] - c[:2]) < r - 0.02]
            touches = np.linalg.norm(samples[0][:2] - c[:2]) < r + 0.3 or \
                np.linalg.norm(samples[-1][:2] - c[:2]) < r + 0.3
            assert not near or touches, "edge through a node"


# -- live updates: nothing replaced stays drawn (v0.5.0 L22-L23) ------------------------------------
class _ProbeScene:
    """Runs every play like manim does and checks it mid-way: at alpha 0.5 the family the
    renderer captured at begin() may only draw parts still live on stage or animating."""

    def __init__(self):
        from types import SimpleNamespace

        self.mobjects = []
        self.renderer = SimpleNamespace(time=0.0)
        self.camera = SimpleNamespace(background_color=None)
        self.ghosts = []
        self.plays = 0

    def add(self, *mobs):
        for m in mobs:
            if m in self.mobjects:
                self.mobjects.remove(m)
            self.mobjects.append(m)

    def remove(self, *mobs):
        self.mobjects = [m for m in self.mobjects if m not in mobs]

    def bring_to_front(self, *mobs):
        self.add(*mobs)

    def wait(self, *_a, **_k):
        pass

    def get_mobject_family_members(self):
        return [p for m in self.mobjects for p in m.get_family()]

    def play(self, *anims, run_time=None, **_):
        from manim.animation.animation import prepare_animation
        from manim.utils.family import extract_mobject_family_members as family

        prepared = [prepare_animation(a) for a in anims]
        for anim in prepared:
            anim._setup_scene(self)
            anim.begin()
            if anim.mobject not in self.get_mobject_family_members():
                self.add(anim.mobject)
        moving = family(self.mobjects)
        for anim in prepared:
            anim.interpolate(0.5)
        drawn = {id(m) for m in family(moving, only_those_with_points=True)}
        live = {id(m) for m in family(self.mobjects + [a.mobject for a in prepared],
                                      only_those_with_points=True)}
        self.ghosts.extend(drawn - live)
        for anim in prepared:
            anim.interpolate(1.0)
            anim.finish()
            anim.clean_up_from_scene(self)
        self.plays += 1


@pytest.mark.parametrize(("topic", "scene"), TEMPLATE_SCENES, ids=IDS)
def test_mid_animation_draws_only_live_parts(topic, scene):
    from manim import tempconfig

    from colabgram.director import Director
    from colabgram.fonts import register_fonts
    from colabgram.handlers import HANDLERS

    register_fonts()
    w, h = FRAMES["landscape"]
    with tempconfig({"frame_width": w, "frame_height": h}):
        probe = _ProbeScene()
        d = Director(probe, normalize_script({"theme": "aurora", "scenes": [{"wait": 1}]}))
        HANDLERS[scene["type"]](d, **scene["params"])
    assert probe.plays > 2
    assert not probe.ghosts


class _FrameProbe(_ProbeScene):
    """Like _ProbeScene, but calls ``check(family)`` at a quarter, half and three quarters of
    every play: what a viewer sees mid-animation."""

    def __init__(self, check):
        super().__init__()
        self.check = check

    def play(self, *anims, run_time=None, **_):
        from manim.animation.animation import prepare_animation

        prepared = [prepare_animation(a) for a in anims]
        for anim in prepared:
            anim._setup_scene(self)
            anim.begin()
            if anim.mobject not in self.get_mobject_family_members():
                self.add(anim.mobject)
        for alpha in (0.25, 0.5, 0.75):
            for anim in prepared:
                anim.interpolate(alpha)
            self.check(self.get_mobject_family_members())
        for anim in prepared:
            anim.interpolate(1.0)
            anim.finish()
            anim.clean_up_from_scene(self)
        self.plays += 1


def _git_frames(check):
    from manim import tempconfig

    from colabgram.director import Director
    from colabgram.fonts import register_fonts
    from colabgram.handlers import HANDLERS

    register_fonts()
    w, h = FRAMES["landscape"]
    scenes = [s for t, s in TEMPLATE_SCENES if s["type"] == "graph_git"]
    assert any("rebase" in " ".join(s["params"]["steps"]) for s in scenes)
    for scene in scenes:
        with tempconfig({"frame_width": w, "frame_height": h}):
            probe = _FrameProbe(check)
            d = Director(probe, normalize_script({"theme": "cyber", "scenes": [{"wait": 1}]}))
            HANDLERS["graph_git"](d, **scene["params"])


def _shown(m):
    return any(p.has_points() and (p.get_fill_opacity() > 0.05 or p.get_stroke_opacity() > 0.05)
               for p in m.get_family())


def test_git_commits_never_draw_on_top_of_each_other_mid_animation():
    """A rebase copy never slides over the original commits: at every moment two visible
    commit circles stay apart."""
    clashes = []

    def check(family):
        circles = [m for m in family if getattr(m, "name", "") == "graph_node" and _shown(m)]
        for i, a in enumerate(circles):
            for b in circles[i + 1:]:
                gap = np.linalg.norm(a.get_center()[:2] - b.get_center()[:2])
                if gap < (a.width + b.width) / 2 - 0.02:
                    clashes.append(round(float(gap), 2))

    _git_frames(check)
    assert not clashes


def test_git_command_label_never_shows_two_commands_at_once():
    """The label swaps cleanly: the previous `git ...` is gone before the next one shows."""
    from manim import Text

    doubles = []

    def check(family):
        seen = [t.text for t in family if isinstance(t, Text) and t.text.startswith("git") and _shown(t)]
        if len(seen) > 1:
            doubles.append(seen)

    _git_frames(check)
    assert not doubles


@pytest.mark.parametrize("kind", ["graph_dijkstra", "graph_ring"])
def test_replaced_values_leave_the_scene(kind, layout_director):
    """An updated distance / load leaves no old copy on screen after its step."""
    scene = next(s for _, s in TEMPLATE_SCENES if s["type"] == kind)
    d = _run(kind, scene["params"], "landscape", layout_director)
    stage = {id(m) for m in d.stage.get_family()}
    extra = [m for m in d.scene.mobjects if id(m) not in stage and any(
        p.has_points() and isinstance(p, __import__("manim").Text) for p in m.get_family())]
    assert not extra


# -- docs ------------------------------------------------------------------------------------
def test_engine_doc_covers_primitives_and_its_example_validates():
    doc = (ROOT / "docs/engines/graph.md").read_text(encoding="utf-8")
    for name in (*NAMES, *TOPICS):
        assert f"`{name}`" in doc, name
    for name in NAMES:
        for param in PRIMITIVES[name].param_map:
            assert f"| `{param}` |" in doc, (name, param)
    blocks = re.findall(r"```yaml\n(.*?)```", doc, re.S)
    assert blocks
    for block in blocks:
        normalize_script(yaml.safe_load(block))
