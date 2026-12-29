
from ortools.sat.python import cp_model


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
# 3. Define room dimensions
# ==========================================

room_width = 12
room_length = 14


# ==========================================
# 4. Create decision variables
# ==========================================

x = model.new_int_var(
    0,
    plot_width,
    "master_x"
)

y = model.new_int_var(
    0,
    plot_length,
    "master_y"
)


# ==========================================
# 5. Add plot boundary constraints
# ==========================================

model.add(
    x + room_width <= plot_width
)

model.add(
    y + room_length <= plot_length
)


# ==========================================
# 6. Add user spatial requirement
# ==========================================

# Entire master bedroom must be in left half

model.add(
    x + room_width <= plot_width // 2
)


# ==========================================
# 7. Create solver
# ==========================================

solver = cp_model.CpSolver()

solver.parameters.max_time_in_seconds = 5.0


# ==========================================
# 8. Solve the constraint model
# ==========================================

status = solver.solve(model)


# ==========================================
# 9. Display results
# ==========================================

print("\n===== CP-SAT BASIC ROOM PLACEMENT =====")

print("Solver status:", solver.status_name(status))


if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):

    room_x = solver.value(x)
    room_y = solver.value(y)

    print("\nPlot dimensions:")
    print(f"{plot_width} x {plot_length} ft")

    print("\nMaster bedroom:")

    print("X coordinate:", room_x)
    print("Y coordinate:", room_y)

    print("Width:", room_width)
    print("Length:", room_length)

    print("Area:", room_width * room_length, "sqft")

    print("\nRoom boundaries:")

    print("Left:", room_x)
    print("Right:", room_x + room_width)
    print("Top:", room_y)
    print("Bottom:", room_y + room_length)

    assert room_x >= 0
    assert room_y >= 0

    assert room_x + room_width <= plot_width

    assert room_y + room_length <= plot_length

    assert room_x + room_width <= plot_width // 2

    print("\nAll room placement constraints passed!")

elif status == cp_model.INFEASIBLE:

    print("No feasible room placement exists.")

else:

    print("Solver could not establish a solution.")
