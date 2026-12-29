
from ortools.sat.python import cp_model
from itertools import combinations


# ==========================================
# 1. Create constraint model
# ==========================================

model = cp_model.CpModel()


# ==========================================
# 2. Define plot dimensions
# ==========================================

plot_width = 30
plot_length = 40


# ==========================================
# 3. Define room requirements
# ==========================================

rooms = [
    {
        "id": "living_1",
        "type": "LivingRoom",
        "width": 16,
        "length": 18,
    },
    {
        "id": "master_1",
        "type": "MasterRoom",
        "width": 12,
        "length": 14,
    },
    {
        "id": "kitchen_1",
        "type": "Kitchen",
        "width": 10,
        "length": 12,
    },
    {
        "id": "bathroom_1",
        "type": "Bathroom",
        "width": 6,
        "length": 8,
    },
]


# ==========================================
# 4. Store room variables and intervals
# ==========================================

room_variables = {}

x_intervals = []

y_intervals = []


# ==========================================
# 5. Create variables for each room
# ==========================================

for room in rooms:

    room_id = room["id"]

    width = room["width"]

    length = room["length"]

    # Unknown room coordinates

    x = model.new_int_var(
        0,
        plot_width,
        f"{room_id}_x",
    )

    y = model.new_int_var(
        0,
        plot_length,
        f"{room_id}_y",
    )

    # Plot boundary constraints

    model.add(x + width <= plot_width)

    model.add(y + length <= plot_length)

    # Horizontal interval

    x_interval = model.new_fixed_size_interval_var(
        x,
        width,
        f"{room_id}_x_interval",
    )

    # Vertical interval

    y_interval = model.new_fixed_size_interval_var(
        y,
        length,
        f"{room_id}_y_interval",
    )

    x_intervals.append(x_interval)

    y_intervals.append(y_interval)

    room_variables[room_id] = {
        "x": x,
        "y": y,
        "width": width,
        "length": length,
        "type": room["type"],
    }


# ==========================================
# 6. Prevent room overlap
# ==========================================

model.add_no_overlap_2d(
    x_intervals,
    y_intervals,
)


# ==========================================
# 7. Create solver
# ==========================================

solver = cp_model.CpSolver()

solver.parameters.max_time_in_seconds = 10.0


# ==========================================
# 8. Solve
# ==========================================

status = solver.solve(model)

print("\n===== CP-SAT MULTIPLE ROOM PLACEMENT =====")

print("Solver status:", solver.status_name(status))

solved_rooms = []


# ==========================================
# 9. Extract solved room geometry
# ==========================================

if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):

    for room_id, variables in room_variables.items():

        geometry = {
            "id": room_id,
            "type": variables["type"],
            "x": solver.value(variables["x"]),
            "y": solver.value(variables["y"]),
            "width": variables["width"],
            "length": variables["length"],
        }

        solved_rooms.append(geometry)

        print("\nRoom:", room_id)

        print("Type:", geometry["type"])

        print("X:", geometry["x"])

        print("Y:", geometry["y"])

        print("Width:", geometry["width"])

        print("Length:", geometry["length"])


    # ======================================
    # 10. Validate plot boundaries
    # ======================================

    for room in solved_rooms:

        assert room["x"] >= 0

        assert room["y"] >= 0

        assert (
            room["x"] + room["width"]
            <= plot_width
        )

        assert (
            room["y"] + room["length"]
            <= plot_length
        )

    print("\nPlot boundary validation - PASS")


    # ======================================
    # 11. Independently validate room overlap
    # ======================================

    for room_a, room_b in combinations(
        solved_rooms, 2
    ):

        separated = (

            room_a["x"] + room_a["width"]
            <= room_b["x"]

            or

            room_b["x"] + room_b["width"]
            <= room_a["x"]

            or

            room_a["y"] + room_a["length"]
            <= room_b["y"]

            or

            room_b["y"] + room_b["length"]
            <= room_a["y"]

        )

        assert separated, (
            f"Overlap detected between "
            f"{room_a['id']} and {room_b['id']}"
        )

    print("Room overlap validation - PASS")


    # ======================================
    # 12. Calculate area utilization
    # ======================================

    total_room_area = sum(
        room["width"] * room["length"]
        for room in solved_rooms
    )

    plot_area = plot_width * plot_length

    utilization = (
        total_room_area / plot_area
    ) * 100

    print("\nTotal rooms:", len(solved_rooms))

    print("Plot area:", plot_area, "sqft")

    print("Total room area:", total_room_area, "sqft")

    print(
        f"Room area utilization: {utilization:.2f}%"
    )

    print("\nAll multiple room placement tests passed!")


elif status == cp_model.INFEASIBLE:

    print("No feasible room arrangement exists.")

    raise SystemExit(1)


else:

    print("Solver could not establish a solution.")

    raise SystemExit(1)
