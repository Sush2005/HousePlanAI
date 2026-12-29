
import math


ROOM_TYPES_V2 = [
    "LivingRoom",
    "MasterRoom",
    "Kitchen",
    "Bathroom",
    "CommonRoom",
    "Balcony",
    "DiningRoom",
    "Storage",
]


# Lower number = preferred earlier when choosing
# optional direct accessibility edges.
TYPE_PRIORITY = {
    "LivingRoom": 0,
    "CommonRoom": 1,
    "Kitchen": 2,
    "MasterRoom": 3,
    "DiningRoom": 4,
    "Storage": 5,
    "Bathroom": 6,
    "Balcony": 7,
}


def _pair(a, b):

    a = int(a)
    b = int(b)

    if a <= b:
        return (a, b)

    return (b, a)


class _DSU:

    def __init__(self, nodes):

        self.parent = {
            int(x): int(x)
            for x in nodes
        }

        self.rank = {
            int(x): 0
            for x in nodes
        }


    def find(self, x):

        x = int(x)

        if self.parent[x] != x:

            self.parent[x] = self.find(
                self.parent[x]
            )

        return self.parent[x]


    def union(self, a, b):

        ra = self.find(a)
        rb = self.find(b)

        if ra == rb:
            return False

        if self.rank[ra] < self.rank[rb]:

            ra, rb = rb, ra

        self.parent[rb] = ra

        if self.rank[ra] == self.rank[rb]:

            self.rank[ra] += 1

        return True


def room_types_from_layout_v1(
    final_layout,
    room_mask,
):

    active = [
        int(i)
        for i in range(
            len(room_mask)
        )
        if bool(
            float(room_mask[i]) > 0.5
        )
    ]


    result = {}

    for owner in active:

        type_vector = (
            final_layout[
                owner,
                6:14
            ]
        )

        if hasattr(
            type_vector,
            "detach"
        ):

            type_vector = (
                type_vector
                .detach()
                .cpu()
            )


        values = [
            float(x)
            for x in type_vector
        ]


        if len(values) != 8:

            raise ValueError(
                "Expected 8-dimensional "
                "room-type vector."
            )


        type_index = max(
            range(8),
            key=lambda i: values[i],
        )


        result[owner] = (
            ROOM_TYPES_V2[
                type_index
            ]
        )


    return result


def _line_length(line):

    x1 = float(
        line["x1"]
    )

    y1 = float(
        line["y1"]
    )

    x2 = float(
        line["x2"]
    )

    y2 = float(
        line["y2"]
    )

    return math.hypot(
        x2 - x1,
        y2 - y1,
    )


def _direct_candidates_v1(
    semantic_geometry,
):

    # --------------------------------------------------------
    # One candidate per unique direct room pair.
    #
    # Store the longest continuous internal-wall segment
    # available for that pair.
    # --------------------------------------------------------

    by_pair = {}


    for line in semantic_geometry[
        "internal_lines"
    ]:

        pair = _pair(
            line["owner_a"],
            line["owner_b"],
        )

        length = _line_length(
            line
        )


        if (
            pair not in by_pair
            or
            length
            >
            by_pair[pair][
                "max_length"
            ]
        ):

            by_pair[pair] = {
                "pair":
                    pair,

                "max_length":
                    float(length),
            }


    return list(
        by_pair.values()
    )


def _edge_priority_key(
    candidate,
    room_types,
):

    a, b = candidate[
        "pair"
    ]

    type_a = room_types[a]
    type_b = room_types[b]


    pa = TYPE_PRIORITY[
        type_a
    ]

    pb = TYPE_PRIORITY[
        type_b
    ]


    # --------------------------------------------------------
    # Architectural ranking used by the validated Step 110:
    #
    # Prefer edges involving the highest-priority room type.
    # Then use the second endpoint priority.
    # Then prefer a longer continuous wall.
    # Finally owner IDs give deterministic tie-breaking.
    # --------------------------------------------------------

    first_priority = min(
        pa,
        pb
    )

    second_priority = max(
        pa,
        pb
    )


    return (
        first_priority,
        second_priority,
        -float(
            candidate[
                "max_length"
            ]
        ),
        int(a),
        int(b),
    )


def construct_accessibility_tree_v1(
    final_layout,
    room_mask,
    semantic_geometry,
    adaptive_geometry,
):

    # --------------------------------------------------------
    # ACTIVE ROOMS
    # --------------------------------------------------------

    active_rooms = [
        int(i)
        for i in range(
            len(room_mask)
        )
        if bool(
            float(room_mask[i]) > 0.5
        )
    ]


    if not active_rooms:

        return {
            "active_rooms": [],
            "room_types": {},
            "mandatory_attachment_edges": [],
            "selected_direct_edges": [],
            "selected_edges": [],
            "attachment_edge_count": 0,
            "direct_edge_count": 0,
            "total_edge_count": 0,
            "connected": True,
            "is_tree": True,
        }


    room_types = (
        room_types_from_layout_v1(
            final_layout,
            room_mask,
        )
    )


    # --------------------------------------------------------
    # DSU
    # --------------------------------------------------------

    dsu = _DSU(
        active_rooms
    )


    # --------------------------------------------------------
    # MANDATORY ATTACHMENTS FIRST
    # --------------------------------------------------------

    attachment_edges = []


    for attachment in adaptive_geometry[
        "attachments"
    ]:

        pair = _pair(
            attachment[
                "owner_a"
            ],
            attachment[
                "owner_b"
            ],
        )

        attachment_edges.append(
            pair
        )


    attachment_edges = sorted(
        set(
            attachment_edges
        )
    )


    attachment_cycle_failures = []


    for pair in attachment_edges:

        a, b = pair

        joined = dsu.union(
            a,
            b
        )

        if not joined:

            attachment_cycle_failures.append(
                pair
            )


    # --------------------------------------------------------
    # DIRECT CANDIDATES
    # --------------------------------------------------------

    candidates = (
        _direct_candidates_v1(
            semantic_geometry
        )
    )


    candidates = sorted(
        candidates,
        key=lambda item:
            _edge_priority_key(
                item,
                room_types,
            )
    )


    # --------------------------------------------------------
    # KRUSKAL-LIKE COMPLETION
    # --------------------------------------------------------

    selected_direct_edges = []


    for candidate in candidates:

        a, b = candidate[
            "pair"
        ]

        if dsu.union(
            a,
            b
        ):

            selected_direct_edges.append(
                (a, b)
            )


    # --------------------------------------------------------
    # CONNECTIVITY
    # --------------------------------------------------------

    roots = {
        dsu.find(room)
        for room
        in active_rooms
    }

    connected = (
        len(roots) <= 1
    )


    selected_edges = (
        [
            {
                "kind":
                    "attachment",

                "pair":
                    pair,
            }
            for pair
            in attachment_edges
        ]

        +

        [
            {
                "kind":
                    "direct",

                "pair":
                    pair,
            }
            for pair
            in selected_direct_edges
        ]
    )


    total_edge_count = len(
        selected_edges
    )


    expected_tree_edges = max(
        0,
        len(active_rooms) - 1
    )


    is_tree = (
        connected
        and
        len(
            attachment_cycle_failures
        ) == 0
        and
        total_edge_count
        ==
        expected_tree_edges
    )


    return {
        "active_rooms":
            active_rooms,

        "room_types":
            room_types,

        "mandatory_attachment_edges":
            attachment_edges,

        "selected_direct_edges":
            selected_direct_edges,

        "selected_edges":
            selected_edges,

        "attachment_edge_count":
            len(
                attachment_edges
            ),

        "direct_edge_count":
            len(
                selected_direct_edges
            ),

        "total_edge_count":
            total_edge_count,

        "expected_tree_edges":
            expected_tree_edges,

        "attachment_cycle_failures":
            attachment_cycle_failures,

        "connected":
            connected,

        "is_tree":
            is_tree,
    }
