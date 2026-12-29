import json

import os

import torch



from models.diffusion_v21 import GeometryRoomDiffusion

from models.text_encoder import TextEncoder

from utils.gemini_house_parser_v1 import (
    parse_house_request_with_gemini,
)



from utils.architectural_spec_v1 import (

    validate_architectural_spec,

    split_architectural_spec,

)



from utils.automatic_layout_init_v1 import (

    generate_layout_init,

)



from utils.plot_aware_semantic_planner_v1 import (

    plan_plot_aware_semantic_layout_v1,

)



from utils.final_geometry_pipeline import (

    generate_final_geometry,

)



from utils.hard_relationship_enforcement_v1 import (

    enforce_hard_relationships,

)



from utils.architectural_post_refinement_v1 import (

    enforce_architectural_post_refinement_v1,

)



from utils.semantic_relationship_placement_v1 import (
    enforce_semantic_relationship_placement_v1,
)


from utils.whole_house_connectivity_repair_v1 import (

    repair_whole_house_connectivity_v1,

)



from utils.bedroom_suite_enforcement_v1 import (

    enforce_bedroom_suites_v1,

)



from utils.architectural_semantic_audit_v1 import (

    audit_architectural_semantics_v1,

)





# ============================================================

# SETTINGS

# ============================================================



DEVICE = torch.device(

    "cuda" if torch.cuda.is_available() else "cpu"

)



CHECKPOINT_PATH = os.path.join(

    "models",

    "epoch_20.pt",

)



PRIORS_PATH = os.path.join(

    "configs",

    "room_geometry_priors.json",

)





# ============================================================

# USER REQUEST -> GEMINI 3.8 FLASH

# ============================================================


USER_REQUEST = os.environ.get(
    "HOUSEPLAN_USER_REQUEST",
    ""
).strip()

if not USER_REQUEST:
    raise RuntimeError(
        "No house requirement was received."
    )


GEMINI_API_KEY = os.environ.get(
    "GEMINI_API_KEY"
)


if not GEMINI_API_KEY:

    raise RuntimeError(
        "GEMINI_API_KEY is not set.\n"
        "PowerShell example:\n"
        '$env:GEMINI_API_KEY="YOUR_KEY_HERE"'
    )


print()
print("=" * 90)
print("NATURAL-LANGUAGE USER INPUT")
print("=" * 90)
print(USER_REQUEST)

print()
print("Parsing with Gemini 3.8 Flash...")


gemini_result = (
    parse_house_request_with_gemini(
        user_request=USER_REQUEST,
        api_key=GEMINI_API_KEY,
        model_name="gemini-3.8-flash",
    )
)


spec = gemini_result[
    "house_spec"
]


print()
print("GEMINI ARCHITECTURAL SPECIFICATION")
print("-" * 90)
print(
    json.dumps(
        spec,
        indent=2,
    )
)


# Save the parsed specification for inspection/reproducibility.
os.makedirs(
    "generated",
    exist_ok=True,
)

with open(
    os.path.join(
        "generated",
        "latest_user_architectural_spec.json",
    ),
    "w",
    encoding="utf-8",
) as f:

    json.dump(
        spec,
        f,
        indent=2,
    )


# ============================================================

# GEOMETRY PRINT HELPER

# ============================================================



def print_active_geometry(

    title,

    geometry,

    room_mask,

    slot_to_room,

    plot=None,

):

    print()

    print(title)

    print("-" * 90)



    layout = geometry[0].detach().cpu()

    mask = room_mask[0].detach().cpu()



    for slot in range(layout.shape[0]):



        if not bool(mask[slot]):

            continue



        room = slot_to_room.get(

            slot,

            {},

        )



        room_id = room.get(

            "id",

            f"slot_{slot}",

        )



        room_type = room.get(

            "type",

            "Unknown",

        )



        cx = float(layout[slot, 0])

        cy = float(layout[slot, 1])

        w = float(layout[slot, 2])

        h = float(layout[slot, 3])



        line = (

            f"{slot:2d} "

            f"{room_id:18s} "

            f"{room_type:12s} "

            f"cx={cx:.4f} "

            f"cy={cy:.4f} "

            f"w={w:.4f} "

            f"h={h:.4f}"

        )



        if plot is not None:



            physical_w = (

                w

                * float(plot["width"])

            )



            physical_h = (

                h

                * float(plot["length"])

            )



            line += (

                f" | "

                f"{physical_w:.2f} x "

                f"{physical_h:.2f} "

                f"{plot['unit']}"

            )



        print(line)





# ============================================================

# START

# ============================================================



print()

print("=" * 90)

print(

    "FULL PLOT-AWARE V2.1 ARCHITECTURAL "

    "13-STAGE TEST"

)

print("=" * 90)



print(

    "Device:",

    DEVICE,

)



print(

    "Checkpoint:",

    CHECKPOINT_PATH,

)



print(

    "Plot:",

    f"{spec['plot']['width']} x "
    f"{spec['plot']['length']} "
    f"{spec['plot']['unit']}"

)





# ============================================================

# 1. VALIDATE SPECIFICATION

# ============================================================



print()

print(

    "[1/13] Validating specification..."

)



validation = (

    validate_architectural_spec(

        spec

    )

)



print(

    "Valid:",

    validation["valid"],

)



print(

    "Errors:",

    validation["errors"],

)



print(

    "Warnings:",

    validation["warnings"],

)



if not validation["valid"]:



    raise RuntimeError(

        "Architectural specification failed."

    )





# ============================================================

# 2. SPLIT SPECIFICATION

# ============================================================



print()

print(

    "[2/13] Splitting specification..."

)



split = (

    split_architectural_spec(

        spec

    )

)



model_spec = (

    split["model_spec"]

)



complete_spec = (

    split["complete_spec"]

)



architectural_rooms = (

    split["architectural_rooms"]

)



plot = (

    split["plot"]

)



print(

    "Learned rooms:",

    len(

        model_spec["rooms"]

    ),

)



print(

    "Architectural-only rooms:",

    [

        room["id"]

        for room

        in architectural_rooms

    ],

)





# ============================================================

# 3. LOAD PRIORS

# ============================================================



print()

print(

    "[3/13] Loading geometry priors..."

)



with open(

    PRIORS_PATH,

    "r",

    encoding="utf-8",

) as f:



    ROOM_GEOMETRY_PRIORS = (

        json.load(f)

    )



print(

    "Loaded priors:",

    len(

        ROOM_GEOMETRY_PRIORS

    ),

)





# ============================================================

# 4. AUTOMATIC LAYOUT INIT

# ============================================================



print()

print(

    "[4/13] Generating Layout-Init..."

)



init_result = (

    generate_layout_init(

        model_spec,

        ROOM_GEOMETRY_PRIORS,

    )

)



layout_init = (

    init_result[

        "layout_init"

    ]

)



room_mask = (

    init_result[

        "room_mask"

    ]

)



slot_to_room = (

    init_result[

        "slot_to_room"

    ]

)



print(

    "Layout:",

    tuple(

        layout_init.shape

    ),

)



print(

    "Active rooms:",

    int(

        room_mask.sum().item()

    ),

)





# ============================================================

# 5. PLOT-AWARE SEMANTIC PLANNER

# ============================================================



print()

print(

    "[5/13] Running Plot-Aware "

    "Semantic Planner..."

)



plot_result = (

    plan_plot_aware_semantic_layout_v1(

        layout_init=

            layout_init,



        room_mask=

            room_mask,



        model_spec=

            model_spec,



        complete_spec=

            complete_spec,



        slot_to_room=

            slot_to_room,



        architectural_rooms=

            architectural_rooms,

    )

)



print(

    "Planner success:",

    plot_result["success"],

)



print(

    "Boundary failures:",

    plot_result[

        "boundary_failures"

    ],

)



print(

    "Illegal overlaps:",

    plot_result[

        "illegal_overlaps"

    ],

)



if not plot_result["success"]:



    raise RuntimeError(

        "Plot-aware planner failed."

    )





semantic_layout = (

    plot_result[

        "layout_init"

    ]

)



room_mask = (

    plot_result[

        "room_mask"

    ]

)



slot_to_room = (

    plot_result[

        "slot_to_room"

    ]

)





print_active_geometry(

    "PLOT-AWARE GEOMETRY",

    semantic_layout,

    room_mask,

    slot_to_room,

    plot,

)





# ============================================================

# 6. LOAD T5 + V2.1

# ============================================================



print()

print(

    "[6/13] Loading T5 + V2.1..."

)



text_encoder = TextEncoder(

    model_name="t5-base",

    max_text_tokens=256,

    freeze=True,

)



text_encoder = (

    text_encoder.to(

        DEVICE

    )

)



text_encoder.eval()





text_dim = (

    text_encoder.hidden_dim

)





checkpoint = torch.load(

    CHECKPOINT_PATH,

    map_location=DEVICE,

    weights_only=False,

)





cfg = (

    checkpoint[

        "config"

    ]

)





model = (

    GeometryRoomDiffusion(

        cfg=cfg,

        text_dim=text_dim,

    )

)





model.load_state_dict(

    checkpoint[

        "model"

    ]

)





model = model.to(

    DEVICE

)



model.eval()





print(

    "Checkpoint version:",

    checkpoint.get(

        "version",

        "unknown",

    ),

)



print(

    "Epoch index:",

    checkpoint.get(

        "epoch",

        "unknown",

    ),

)



print(

    "Parameters:",

    f"{sum(p.numel() for p in model.parameters()):,}",

)





# ============================================================

# 7. V2.1 REFINEMENT

# ============================================================



print()

print(

    "[7/13] Running trained V2.1..."

)





semantic_layout_device = (

    semantic_layout.to(

        DEVICE

    )

)



room_mask_device = (

    room_mask.to(

        DEVICE

    )

)





with torch.no_grad():



    text_emb, text_mask = (

        text_encoder(

            [USER_REQUEST],

            DEVICE,

        )

    )





with torch.no_grad():



    geometry_result = (

        generate_final_geometry(

            model=model,



            layout_init=

                semantic_layout_device,



            text_emb=

                text_emb,



            text_mask=

                text_mask,



            room_mask=

                room_mask_device,



            inference_t=25,



            min_room_size=0.02,



            connectivity_threshold=0.02,

        )

    )





final_geometry = (

    geometry_result[

        "final_geometry"

    ]

)





print(

    "Geometry shape:",

    tuple(

        final_geometry.shape

    ),

)



print(

    "Finite:",

    bool(

        torch.isfinite(

            final_geometry

        ).all()

    ),

)





print_active_geometry(

    "AFTER V2.1",

    final_geometry,

    room_mask_device,

    slot_to_room,

    plot,

)





# ============================================================

# 8. HARD RELATIONSHIPS

# ============================================================



print()

print(

    "[8/13] Enforcing hard relationships..."

)





hard_result = (

    enforce_hard_relationships(

        final_geometry,

        model_spec,

        slot_to_room,

    )

)





final_geometry = (

    hard_result[

        "final_geometry"

    ]

)





print(

    "Success:",

    hard_result[

        "success"

    ],

)



print(

    "Moves:",

    hard_result[

        "moves"

    ],

)



print(

    "Failures:",

    hard_result[

        "hard_failures"

    ],

)





# ============================================================

# 9. ARCHITECTURAL POST-REFINEMENT

# ============================================================



print()

print(

    "[9/13] Architectural post-refinement..."

)





arch_result = (

    enforce_architectural_post_refinement_v1(

        final_geometry=

            final_geometry,



        room_mask=

            room_mask_device,



        complete_spec=

            complete_spec,



        slot_to_room=

            slot_to_room,

    )

)





final_geometry = (

    arch_result[

        "final_geometry"

    ]

)





print(

    "Post-refinement success:",

    arch_result[

        "success"

    ],

)



print(

    "Failures:",

    arch_result[

        "failures"

    ],

)



print(

    "Illegal overlaps:",

    arch_result[

        "illegal_overlaps"

    ],

)





print()

print(

    "Post-refinement records:"

)





for record in (

    arch_result[

        "records"

    ]

):

    print(record)





print_active_geometry(

    "AFTER ARCHITECTURAL POST-REFINEMENT",

    final_geometry,

    room_mask_device,

    slot_to_room,

    plot,

)





# ============================================================
# 10. SEMANTIC RELATIONSHIP PLACEMENT
# ============================================================

print()
print("=" * 90)
print("[10/13] SEMANTIC RELATIONSHIP PLACEMENT")
print("=" * 90)

semantic_relation_result = enforce_semantic_relationship_placement_v1(
    final_geometry=final_geometry,
    room_mask=room_mask_device,
    complete_spec=complete_spec,
    slot_to_room=slot_to_room,
    near_threshold=0.12,
)

final_geometry = semantic_relation_result["final_geometry"]

print(
    "Semantic relationship placement success:",
    semantic_relation_result["success"],
)

print()
print("Semantic placement records:")
if semantic_relation_result["records"]:
    for record in semantic_relation_result["records"]:
        print(record)
else:
    print("None")

print()
print("Semantic relationship checks:")
if semantic_relation_result["checks"]:
    for check in semantic_relation_result["checks"]:
        print(check)
else:
    print("None")

print()
print("Semantic placement failures:")
if semantic_relation_result["failures"]:
    for failure in semantic_relation_result["failures"]:
        print(failure)
else:
    print("None")

print_active_geometry(
    "AFTER SEMANTIC RELATIONSHIP PLACEMENT",
    final_geometry,
    room_mask_device,
    slot_to_room,
    plot,
)


# ============================================================

# 11. WHOLE-HOUSE CONNECTIVITY REPAIR

# ============================================================



print()

print("=" * 90)

print(

    "[11/13] WHOLE-HOUSE CONNECTIVITY REPAIR"

)

print("=" * 90)





connectivity_result = (

    repair_whole_house_connectivity_v1(

        final_geometry=

            final_geometry,



        room_mask=

            room_mask_device,



        slot_to_room=

            slot_to_room,



        complete_spec=

            complete_spec,



        max_iterations=12,

    )

)





final_geometry = (

    connectivity_result[

        "final_geometry"

    ]

)





print(

    "Connectivity repair success:",

    connectivity_result[

        "success"

    ],

)





# ------------------------------------------------------------

# PROTECTED RELATIONSHIPS

# ------------------------------------------------------------



print()

print(

    "Protected relationships:"

)



protected_relationships = (

    connectivity_result.get(

        "protected_relationships",

        [],

    )

)



if protected_relationships:



    for relation in (

        protected_relationships

    ):

        print(

            " ",

            relation,

        )



else:



    print(

        "  None"

    )





# ------------------------------------------------------------

# COMPONENTS BEFORE

# ------------------------------------------------------------



print()

print(

    "Components BEFORE:"

)





for component in (

    connectivity_result[

        "components_before"

    ]

):

    print(

        " ",

        component,

    )





# ------------------------------------------------------------

# REPAIR RECORDS

# ------------------------------------------------------------



print()

print(

    "Repair records:"

)





if connectivity_result[

    "records"

]:



    for record in (

        connectivity_result[

            "records"

        ]

    ):

        print(

            record

        )



else:



    print(

        "No component movement required."

    )





# ------------------------------------------------------------

# COMPONENTS AFTER

# ------------------------------------------------------------



print()

print(

    "Components AFTER:"

)





for component in (

    connectivity_result[

        "components_after"

    ]

):

    print(

        " ",

        component,

    )





print()

print(

    "Disconnected rooms:",

    connectivity_result[

        "disconnected_rooms"

    ],

)





# ------------------------------------------------------------

# CONNECTIVITY FAILURES

# ------------------------------------------------------------



print()

print(

    "Connectivity failures:"

)





if connectivity_result[

    "failures"

]:



    for failure in (

        connectivity_result[

            "failures"

        ]

    ):

        print(

            failure

        )



else:



    print(

        "None"

    )





print_active_geometry(

    "AFTER WHOLE-HOUSE CONNECTIVITY REPAIR",

    final_geometry,

    room_mask_device,

    slot_to_room,

    plot,

)





# ============================================================

# 12. BEDROOM SUITE ENFORCEMENT

# ============================================================



print()

print("=" * 90)

print(

    "[12/13] BEDROOM SUITE ENFORCEMENT"

)

print("=" * 90)





suite_result = (

    enforce_bedroom_suites_v1(

        final_geometry=

            final_geometry,



        room_mask=

            room_mask_device,



        complete_spec=

            complete_spec,



        slot_to_room=

            slot_to_room,

    )

)





final_geometry = (

    suite_result[

        "final_geometry"

    ]

)





print(

    "Bedroom suite success:",

    suite_result[

        "success"

    ],

)





print()

print(

    "Suite records:"

)



if suite_result[

    "records"

]:



    for record in (

        suite_result[

            "records"

        ]

    ):

        print(

            record

        )



else:



    print(

        "None"

    )





print()

print(

    "Suite checks:"

)



if suite_result[

    "suite_checks"

]:



    for check in (

        suite_result[

            "suite_checks"

        ]

    ):

        print(

            check

        )



else:



    print(

        "None"

    )





print()

print(

    "Suite failures:"

)



if suite_result[

    "failures"

]:



    for failure in (

        suite_result[

            "failures"

        ]

    ):

        print(

            failure

        )



else:



    print(

        "None"

    )





print_active_geometry(

    "AFTER BEDROOM SUITE ENFORCEMENT",

    final_geometry,

    room_mask_device,

    slot_to_room,

    plot,

)





# ============================================================

# 13. STRICT ARCHITECTURAL SEMANTIC AUDIT

# ============================================================



print()

print("=" * 90)

print(

    "[13/13] STRICT ARCHITECTURAL SEMANTIC AUDIT"

)

print("=" * 90)





audit_result = (

    audit_architectural_semantics_v1(

        final_geometry=

            final_geometry,



        room_mask=

            room_mask_device,



        complete_spec=

            complete_spec,



        slot_to_room=

            slot_to_room,



        architectural_spaces=

            plot_result[

                "architectural_spaces"

            ],



        near_threshold=0.12,

    )

)





print(

    "Audit success:",

    audit_result[

        "success"

    ],

)





# ============================================================

# REQUESTED RELATIONSHIPS

# ============================================================



print()

print(

    "REQUESTED RELATIONSHIPS"

)

print("-" * 90)





for item in (

    audit_result[

        "relationship_checks"

    ]

):

    print(

        item

    )





# ============================================================

# ATTACHED BATHROOMS

# ============================================================



print()

print(

    "ATTACHED BATHROOMS"

)

print("-" * 90)





for item in (

    audit_result[

        "attached_bathrooms"

    ]

):

    print(

        item

    )





# ============================================================

# BALCONY

# ============================================================



print()

print(

    "BALCONY CHECK"

)

print("-" * 90)





for item in (

    audit_result[

        "balcony_checks"

    ]

):

    print(

        item

    )





# ============================================================

# ILLEGAL OVERLAPS

# ============================================================



print()

print(

    "ILLEGAL KITCHEN/BATHROOM OVERLAPS"

)

print("-" * 90)





if audit_result[

    "illegal_overlaps"

]:



    for item in (

        audit_result[

            "illegal_overlaps"

        ]

    ):

        print(

            item

        )



else:



    print(

        "None"

    )





# ============================================================

# FINAL CONNECTIVITY GRAPH

# ============================================================



print()

print(

    "FINAL SHARED-WALL GRAPH"

)

print("-" * 90)





for (

    room_id,

    neighbours,

) in (

    audit_result[

        "shared_wall_graph"

    ].items()

):



    print(

        f"{room_id:18s} "

        f"-> {neighbours}"

    )





print()

print(

    "Reachable from Living:",

    audit_result[

        "reachable_from_living"

    ],

)





print(

    "Disconnected rooms:",

    audit_result[

        "disconnected_rooms"

    ],

)





# ============================================================

# ARCHITECTURAL-ONLY SPACES

# ============================================================



print()

print(

    "ARCHITECTURAL-ONLY SPACES"

)

print("-" * 90)





for item in (

    audit_result[

        "architectural_checks"

    ]

):

    print(

        item

    )





# ============================================================

# AUDIT FAILURES

# ============================================================



print()

print(

    "AUDIT FAILURES"

)

print("-" * 90)





if audit_result[

    "failures"

]:



    for failure in (

        audit_result[

            "failures"

        ]

    ):

        print(

            failure

        )



else:



    print(

        "None"

    )





# ============================================================

# AUDIT WARNINGS

# ============================================================



print()

print(

    "AUDIT WARNINGS"

)

print("-" * 90)





if audit_result[

    "warnings"

]:



    for warning in (

        audit_result[

            "warnings"

        ]

    ):

        print(

            warning

        )



else:



    print(

        "None"

    )





# ============================================================

# FINAL VALIDATION VALUES

# ============================================================



relationships_ok = all(

    item[

        "passed"

    ]

    for item in (

        audit_result[

            "relationship_checks"

        ]

    )

)





attached_ok = all(

    item[

        "shared_wall"

    ]

    for item in (

        audit_result[

            "attached_bathrooms"

        ]

    )

)





balcony_ok = all(

    item[

        "shared_wall"

    ]

    for item in (

        audit_result[

            "balcony_checks"

        ]

    )

)





no_illegal_overlap = (

    len(

        audit_result[

            "illegal_overlaps"

        ]

    )

    == 0

)





connected_ok = (

    len(

        audit_result[

            "disconnected_rooms"

        ]

    )

    == 0

)





# ============================================================

# FINAL 13-STAGE VALIDATION

# ============================================================



print()

print("=" * 90)

print(

    "FINAL 13-STAGE VALIDATION"

)

print("=" * 90)





print(
    "Semantic relationship placement:",
    semantic_relation_result["success"],
)


print(

    "Connectivity repair:",

    connectivity_result[

        "success"

    ],

)





print(

    "Bedroom suite:",

    suite_result[

        "success"

    ],

)





print(

    "Requested relationships:",

    relationships_ok,

)





print(

    "Attached bathroom:",

    attached_ok,

)





print(

    "Balcony attachment:",

    balcony_ok,

)





print(

    "No Kitchen/Bath overlap:",

    no_illegal_overlap,

)





print(

    "Whole learned house connected:",

    connected_ok,

)





print(

    "Strict architectural audit:",

    audit_result[

        "success"

    ],

)





# ============================================================

# ARCHITECTURAL-ONLY ROOM SUMMARY

# ============================================================



print()

print(

    "Architectural-only spaces:"

)





for room in (

    plot_result[

        "architectural_spaces"

    ]

):



    print(

        f"  {room['id']} "

        f"({room['type']}) "

        f"{room['physical_width']:.2f} x "

        f"{room['physical_length']:.2f} "

        f"{room['unit']}"

    )





# ============================================================

# OVERALL PASS / FAIL

# ============================================================



print()

print("=" * 90)





full_pass = (
    semantic_relation_result["success"]
    and

    connectivity_result[

        "success"

    ]

    and

    suite_result[

        "success"

    ]

    and

    relationships_ok

    and

    attached_ok

    and

    balcony_ok

    and

    no_illegal_overlap

    and

    connected_ok

    and

    audit_result[

        "success"

    ]

)





if full_pass:



    print(

        "FULL ARCHITECTURAL GEOMETRY: PASS"

    )



    print(

        "READY FOR V4 CONSTRUCTION TEST"

    )



else:



    print(

        "FULL ARCHITECTURAL GEOMETRY: FAIL"

    )



    print(

        "DO NOT SEND TO V4 YET"

    )





print("=" * 90)





# ============================================================

# SAVE ONLY FULLY VALIDATED GEOMETRY

# ============================================================



if full_pass:



    os.makedirs(

        "generated",

        exist_ok=True,

    )



    save_path = os.path.join(

        "generated",

        "validated_geometry_v21.pt",

    )



    torch.save(

        {

            "final_geometry":

                final_geometry

                .detach()

                .cpu(),



            "room_mask":

                room_mask_device

                .detach()

                .cpu(),



            "slot_to_room":

                slot_to_room,



            "plot":

                plot,



            "architectural_spaces":

                plot_result[

                    "architectural_spaces"

                ],



            "complete_spec":

                complete_spec,



            "user_request":

                USER_REQUEST,



            "validation": {
                "semantic_relationship_placement":
                    semantic_relation_result["success"],


                "connectivity":

                    connectivity_result[

                        "success"

                    ],



                "bedroom_suite":

                    suite_result[

                        "success"

                    ],



                "relationships":

                    relationships_ok,



                "attached_bathroom":

                    attached_ok,



                "balcony":

                    balcony_ok,



                "no_kitchen_bath_overlap":

                    no_illegal_overlap,



                "whole_house_connected":

                    connected_ok,



                "strict_audit":

                    audit_result[

                        "success"

                    ],

            },

        },

        save_path,

    )



    print()

    print(

        "Validated geometry saved:"

    )



    print(

        save_path

    )



else:



    print()

    print(

        "Validated geometry NOT saved "

        "because one or more checks failed."

    )





print()

print(

    "Test stops before V4, walls, "

    "doors and final rendering."

)