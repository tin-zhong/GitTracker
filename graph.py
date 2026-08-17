import heapq

ROW_H = 36
LANE_W = 46
NODE_R = 7
MARGIN_X = 24
MARGIN_Y = 20


class CommitNode:
    __slots__ = ("hash", "parents", "subject", "time", "author", "refs", "lane", "row", "color")

    def __init__(self, hash_val, parents, subject, time, author, refs, lane=-1, row=0, color=0):
        self.hash = hash_val
        self.parents = parents
        self.subject = subject
        self.time = time
        self.author = author
        self.refs = refs
        self.lane = lane
        self.row = row
        self.color = color


def parse_refs(decoration: str):
    if not decoration:
        return []
    text = decoration.strip()
    if text.startswith("(") and text.endswith(")"):
        text = text[1:-1]
    result = []
    if "HEAD" in text:
        result.append(("head", "HEAD"))
    for item in text.split(", "):
        item = item.strip()
        if not item or item == "HEAD":
            continue
        if item.startswith("tag: "):
            result.append(("tag", item[5:]))
        elif " -> " in item:
            result.append(("branch", item.split(" -> ", 1)[1]))
        else:
            result.append(("remote", item))
    return result


def layout_commits(raw_commits):
    commits = []
    for raw in raw_commits:
        commits.append(
            CommitNode(
                raw["hash"],
                raw["parents"],
                raw["subject"],
                raw["time"],
                raw["author"],
                parse_refs(raw["refs"]),
            )
        )

    lane_of = {}
    free_lanes = []
    next_lane = 0

    def take_free():
        nonlocal next_lane
        if free_lanes:
            return heapq.heappop(free_lanes)
        lane = next_lane
        next_lane += 1
        return lane

    for i, c in enumerate(commits):
        if c.hash in lane_of:
            lane = lane_of[c.hash]
        else:
            lane = take_free()
            lane_of[c.hash] = lane
        continued = False
        if c.parents:
            p1 = c.parents[0]
            if p1 not in lane_of:
                lane_of[p1] = lane
                continued = True
            for p2 in c.parents[1:]:
                if p2 not in lane_of:
                    lane_of[p2] = take_free()
        if not continued and not (c.parents and lane_of.get(c.parents[0]) == lane):
            heapq.heappush(free_lanes, lane)
        c.lane = lane
        c.row = i

    spans = {}
    for c in commits:
        spans.setdefault(c.lane, [c.row, c.row])
        spans[c.lane][0] = min(spans[c.lane][0], c.row)
        spans[c.lane][1] = max(spans[c.lane][1], c.row)

    final = {}
    col_max = []
    for lane in sorted(spans.keys(), key=lambda k: (spans[k][0], k)):
        lo, hi = spans[lane]
        placed = False
        for idx in range(len(col_max)):
            if col_max[idx] < lo:
                col_max[idx] = max(col_max[idx], hi)
                final[lane] = idx
                placed = True
                break
        if not placed:
            col_max.append(hi)
            final[lane] = len(col_max) - 1

    for c in commits:
        c.lane = final[c.lane]

    return commits, max((c.lane for c in commits), default=0) + 1


def selftest():
    raw = [
        {"hash": "H6", "parents": ["H4"], "refs": "(HEAD -> dev)", "subject": "d2", "time": 6, "author": "a"},
        {"hash": "H5", "parents": ["H3"], "refs": "", "subject": "f1", "time": 5, "author": "a"},
        {"hash": "H4", "parents": ["H2"], "refs": "", "subject": "d1", "time": 4, "author": "a"},
        {"hash": "H3", "parents": ["H1"], "refs": "(feature)", "subject": "m", "time": 3, "author": "a"},
        {"hash": "H2", "parents": ["H1"], "refs": "", "subject": "c", "time": 2, "author": "a"},
        {"hash": "H1", "parents": [], "refs": "(main)", "subject": "root", "time": 1, "author": "a"},
    ]
    commits, lanes = layout_commits(raw)
    by_hash = {c.hash: c for c in commits}
    assert len(commits) == 6
    assert lanes >= 2
    assert by_hash["H6"].lane == by_hash["H4"].lane == by_hash["H2"].lane
    assert by_hash["H5"].lane == by_hash["H3"].lane == by_hash["H1"].lane
    assert by_hash["H3"].lane != by_hash["H4"].lane
    return True
