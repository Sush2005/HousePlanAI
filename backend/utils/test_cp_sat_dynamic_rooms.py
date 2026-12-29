
from ortools.sat.python import cp_model
from itertools import combinations


# ==========================================
# 1. Create model and plot
# ==========================================

model = cp_model.CpModel()

plot_width = 40
plot_length = 50


# ==========================================
# 2. Define room dimension ranges
# ==========================================

rooms = [
    {
        "id": "living_1",
        "min_width": 14,
        "max_width": 20,
        "min_length": 16,
        "max_length": 22,
    },
    {
        "id": "master_1",
        "min_width": 12,
        "max_width": 12,
        "min_length": 14,
        "max_length": 14,
    },
    {
        "id": "kitchen_1",
        "min_width": 8,
        "max_width": 12,
        "min_length": 10,
        "max_length": 14,
    },
    {
        "id": "dining_1",
        "min_width": 10,
        "max_width": 14,
        "min_length": 10,
        "max_length": 14,
    },
    {
        "id": "bathroom_1",
        "min_width": 5,
        "max_width": 8,
        "min_length": 6,
        "max_length": 10,
    },
]


room_variables = {}

x_intervals = []
y_intervals = []


# ==========================================
# 3. Create dynamic room variables
# ==========================================

for room in rooms:

    room_id = room["id"]

    x = model.new_int_var(
        0, plot_width, f"{room_id}_x"
    )

    y = model.new_int_var(
        0, plot_length, f"{room_id}_y"
    )

    width = model.new_int_var(
        room["min_width"],
        room["max_width"],
        f"{room_id}_width",
    )

    length = model.new_int_var(
        room["min_length"],
        room["max_length"],
        f"{room_id}_length",
    )

    # Right and bottom boundaries

    x_end = model.new_int_var(
        0, plot_width, f"{room_id}_x_end"
    )

    y_end = model.new_int_var(
        0, plot_length, f"{room_id}_y_end"
    )

    model.add(x_end == x + width)

    model.add(y_end == y + length)


    # Dynamic interval variables

    x_interval = model.new_interval_var(
        x,
        width,
        x_end,
        f"{room_id}_x_interval",
    )

    y_interval = model.new_interval_var(
        y,
        length,
        y_end,
        f"{room_id}_y_interval",
    )

    x_intervals.append(x_interval)

    y_intervals.append(y_interval)


    # Dynamic room area

    area = model.new_int_var(
        room["min_width"] * room["min_length"],
        room["max_width"] * room["max_length"],
        f"{room_id}_area",
    )

    model.add_multiplication_equality(
        area,
        [width, length],
    )


    room_variables[room_id] = {
        "x": x,
        "y": y,
        "width": width,
        "length": length,
        "x_end": x_end,
        "y_end": y_end,
        "area": area,
    }


# ==========================================
# 4. Prevent room overlaps
# ==========================================

model.add_no_overlap_2d(
    x_intervals,
    y_intervals,
)


# ==========================================
# 5. Retrieve room variables
# ==========================================

living = room_variables["living_1"]

master = room_variables["master_1"]

kitchen = room_variables["kitchen_1"]

dining = room_variables["dining_1"]

bathroom = room_variables["bathroom_1"]


# ==========================================
# 6. Kitchen left of dining
# ==========================================

model.add(
    kitchen["x_end"] <= dining["x"]
)


# ==========================================
# 7. Master bedroom on right half
# ==========================================

model.add(
    master["x"] >= plot_width // 2
)


# ==========================================
# 8. Minimum living room area
# ==========================================

model.add(
    living["area"] >= 250
)


# ==========================================
# 9. Attached bathroom
# ==========================================

# For this exercise, the bathroom must
# touch the right side of the master bedroom.

model.add(
    bathroom["x"] == master["x_end"]
)

# At least 3 feet of shared boundary

model.add(
    bathroom["y"] + 3 <= master["y_end"]
)

model.add(
    master["y"] + 3 <= bathroom["y_end"]
)


# ==========================================
# 10. Create solver
# ==========================================

solver = cp_model.CpSolver()

solver.parameters.max_time_in_seconds = 10.0

status = solver.solve(model)


print("\n===== CP-SAT DYNAMIC ROOM PLACEMENT =====")

print("Solver status:", solver.status_name(status))


# ==========================================
# 11. Extract solution
# ==========================================

if status not in (
    cp_model.OPTIMAL,
    cp_model.FEASIBLE,
):

    print("No solution available.")

    raise SystemExit(1)


solved_rooms = {}


for room_id, variables in room_variables.items():

    geometry = {
        name: solver.value(variable)
        for name, variable in variables.items()
    }

    solved_rooms[room_id] = geometry

    print("\nRoom:", room_id)

    print("X:", geometry["x"])

    print("Y:", geometry["y"])

    print("Width:", geometry["width"])

    print("Length:", geometry["length"])

    print("Area:", geometry["area"], "sqft")


# ==========================================
# 12. Validate plot boundaries
# ==========================================

for room in solved_rooms.values():

    assert room["x"] >= 0

    assert room["y"] >= 0

    assert room["x_end"] <= plot_width

    assert room["y_end"] <= plot_length

print("\nTest 1: Plot boundaries - PASS")


# ==========================================
# 13. Validate non-overlapping geometry
# ==========================================

for a, b in combinations(
    solved_rooms.values(), 2
):

    assert (
        a["x_end"] <= b["x"]

        or b["x_end"] <= a["x"]

        or a["y_end"] <= b["y"]

        or b["y_end"] <= a["y"]
    )

print("Test 2: Room non-overlap - PASS")


# ==========================================
# 14. Validate dynamic dimensions
# ==========================================

for requirement in rooms:

    room = solved_rooms[requirement["id"]]

    assert (
        requirement["min_width"]
        <= room["width"]
        <= requirement["max_width"]
    )

    assert (
        requirement["min_length"]
        <= room["length"]
        <= requirement["max_length"]
    )

    assert (
        room["area"]
        == room["width"] * room["length"]
    )

print("Test 3: Dynamic room dimensions - PASS")


# ==========================================
# 15. Validate directional relationship
# ==========================================

assert (
    solved_rooms["kitchen_1"]["x_end"]
    <= solved_rooms["dining_1"]["x"]
)

print("Test 4: Kitchen left of dining - PASS")


# ==========================================
# 16. Validate master bedroom
# ==========================================

master = solved_rooms["master_1"]

assert master["width"] == 12

assert master["length"] == 14

assert master["x"] >= plot_width // 2

print("Test 5: Master bedroom requirements - PASS")


# ==========================================
# 17. Validate living room area
# ==========================================

assert solved_rooms["living_1"]["area"] >= 250

print("Test 6: Minimum living room area - PASS")


# ==========================================
# 18. Validate bathroom attachment
# ==========================================

bathroom = solved_rooms["bathroom_1"]

assert bathroom["x"] == master["x_end"]

shared_boundary = (
    min(
        master["y_end"],
        bathroom["y_end"],
    )
    -
    max(
        master["y"],
        bathroom["y"],
    )
)

assert shared_boundary >= 3

print("Test 7: Bathroom attachment - PASS")

print(
    "Shared boundary length:",
    shared_boundary,
    "ft",
)


# ==========================================
# 19. Final result
# ==========================================

print("\nAll dynamic room placement tests passed!")
