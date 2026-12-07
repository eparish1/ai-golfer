"""Compact reference cards, not a source of measured in-game conditions.

Hole names: Masters official course map. Features are paraphrased course
notes; these deliberately avoid yardages, which vary by setup and era.
"""
HOLES = {
    1: ("Tea Olive", 4, "Opening dogleg right, with a fairway bunker on the right."),
    2: ("Pink Dogwood", 5, "Downhill dogleg left, with bunkers framing the green."),
    3: ("Flowering Peach", 4, "A short par four where the left side of the green is particularly shallow."),
    4: ("Flowering Crab Apple", 3, "A long par three with bunkers guarding the green."),
    5: ("Magnolia", 4, "An uphill dogleg left with deep fairway bunkers on the inside."),
    6: ("Juniper", 3, "Elevated tee to a green with a pronounced upper-right section."),
    7: ("Pampas", 4, "Narrow tee shot between pines and an elevated, heavily bunkered green."),
    8: ("Yellow Jasmine", 5, "An uphill par five with mounds around the green."),
    9: ("Carolina Cherry", 4, "Downhill off the tee, then back uphill to a green with pronounced tiers."),
    10: ("Camellia", 4, "A long downhill dogleg left. It was the club's original first hole."),
    11: ("White Dogwood", 4, "A downhill approach with a pond left of the green, at the entrance to Amen Corner."),
    12: ("Golden Bell", 3, "Rae's Creek fronts the shallow green. The Hogan Bridge crosses the creek."),
    13: ("Azalea", 5, "A dogleg left around Amen Corner; a tributary of Rae's Creek fronts the green."),
    14: ("Chinese Fir", 4, "The course's bunkerless hole, with a strongly contoured green."),
    15: ("Firethorn", 5, "A pond guards the approach to the green; going for it in two is a classic decision."),
    16: ("Redbud", 3, "A par three over a pond to a green that generally falls toward the water."),
    17: ("Nandina", 4, "An uphill hole with a green that falls away toward the back."),
    18: ("Holly", 4, "An uphill finishing dogleg right, with large bunkers left of the fairway."),
}

# Editorial assignments, not templates or additional game state. The short
# and long lanes deliberately vary sentence length rather than adding chatter.
LANES = {
    "arrival": (
        "Set the scene with a single distinctive detail, then hand off to the first shot.",
        "Treat this as a broadcast reset: orient the viewer and look ahead without summing up the score."),
    "tee": (
        "Frame one choice this tee shot creates. Do not predict which option the player will take.",
        "Lead with a concrete course feature, not the hole number or a yardage readout.",
        "Take the player's-eye view. Connect the first shot to the look at the next one."),
    "approach": (
        "Offer one useful decision: first landing versus final position, if the known lie supports it.",
        "Use the available distance or lie to explain what the player can control.",
        "Do not call a result in advance. Give the uncertainty in the upcoming shot one beat of space."),
    "recovery": (
        "Find the choice between immediate escape and setting up the next shot. Don't assume a blocked angle.",
        "Use the lie as the point of interest. Do not tell the player exactly what club to hit."),
    "green_read": (
        "Talk about the read or the pace, using only the conditions given. No invented break or grain.",
        "This is a next-shot cue. Make it feel like a quiet lead-in, not an instruction manual."),
    "routine": (
        "Start with the result in ordinary spoken golf language. Add a consequence only if one is evident.",
        "Make a short handoff from where the ball finished to the decision it leaves.",
        "Let a routine shot sound routine. Spare the adjectives and vary the rhythm."),
    "hazard": (
        "Make the consequence plain first, then reset the narrative. No inferred route or drop location.",
        "Use a short result call. Don't diagnose swing mechanics or prescribe a ruling."),
    "near_miss": (
        "Give the miss its own beat, then describe the leave, not how the ball got there.",
        "If the distances show why the next stroke matters, say so instead of reading out both numbers."),
    "payoff": (
        "Let the outcome land early. If earlier shots actually support a story, give it one more sentence.",
        "Use restraint: a routine score gets one clean thought; only an exceptional result earns a bigger beat.",
        "The score is a result, not a recap. Use the preceding shot only if it changes the story."),
}

PRE = frozenset(("read_tap","read_putt","read_lag","read_uphill","read_downhill"))
RECOVERY = frozenset(("read_sand","read_recovery","read_chip","read_pitch","follow_color"))
RESULTS = frozenset(("ace","eagle","birdie","par","bogey","double","long_putt"))
HAZARDS = frozenset(("water","out"))
TEES = frozenset(("read_tee","read_par_three","color"))
CLOSE = frozenset(("putt_close","putt_left","putt_off_green","tight"))


def editorial_lane(event):
    if event in ("welcome","turn"):
        return "arrival"
    if event in TEES:
        return "tee"
    if event in PRE:
        return "green_read"
    if event in RECOVERY:
        return "recovery"
    if event.startswith("read_"):
        return "approach"
    if event in RESULTS:
        return "payoff"
    if event in HAZARDS:
        return "hazard"
    if event in CLOSE:
        return "near_miss"
    return "routine"


def editorial_angle(event,hole,edition=0):
    options=LANES[editorial_lane(event)]
    return options[(hole+edition)%len(options)]
