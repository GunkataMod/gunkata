"""Pair each song's encounter choreography with the world it was staged in."""
from dataclasses import replace
from pathlib import Path

from .blocking import stage_targets
from .footing import add_perch_colliders
from .grid_rhythm import add_grid_rhythm
from .lighting import Family, Look
from .terrain import street_geometry

SONGS = {
    "derezzed": ("Derezzed - Grid Pursuit v12", "Daft Punk"),
    "genesis": ("Genesis - Hotel After Hours v8", "Justice"),
    "emperor": ("For The Emperor - Scrap Basilica v11", "Nerdburglars"),
}

BRIEFINGS = {
    "derezzed": (32, "Race rival light cycles and outrun the fall of the city's relay carrier."),
    "genesis": (37, "Cross the ballroom and fight through the service corridors to the getaway car."),
    "emperor": (197, "Fight through a trench siege, under a Warhound, as a Thunderhawk comes down over the breach."),
}

# Short lighting changes around signature set pieces. The rest of each act
# retains its own palette so the warm or cool shift carries information.
PALETTE_CUES = {
    "derezzed": (
        (11.17, 16.17, "244562", "1D2D47", "77F2F9", .36),
        (35.67, 41.17, "315274", "253959", "79F4F5", .42),
        (54.671, 64.184, "254C58", "222F47", "75F5CF", .48),
        (67.67, 73.17, "31436B", "34345F", "B2C0FF", .42),
        (73.17, 78.8, "30545F", "253247", "A7FAF0", .4),
        (79.17, 84.17, "26243E", "171728", "FF9A77", .38),
        (98.67, 104.50, "694A87", "412D68", "FEC4F3", .58),
    ),
    "genesis": (
        (38.692, 47.922, "684568", "392645", "FFB5C8", .35),
        (227.254, 234.50, "364459", "232C42", "FBD69A", .56),
    ),
    "emperor": (
        (64.498, 73.668, "686F5D", "505E52", "DAD28C", .44),
        (143.050, 152.249, "675E58", "575251", "F6B577", .58),
        (200.035, 202.405, "727077", "685C52", "E7B589", .42),
        (202.405, 208.00, "716468", "71656A", "F8D0AB", .46),
        (245.722, 253.09, "70646B", "645361", "E4B398", .55),
        (253.20, 259.00, "76747C", "626575", "F5D2A0", 1.55),
    ),
}

# Palette families for gunkata.lighting: the base look of each act, in seconds, and the colours a
# level keeps for its peaks. With an accent map the cues above are replaced by cues that follow
# the music (docs/charting.md, "Lighting that follows the music").
FAMILIES = {
    # Cyan and blue; enemies turn red when the grid lights up, and the carrier arrives in red.
    "derezzed": Family(
        acts=((0.0, Look("192E4A", "3B607A", "88D8FF")), (33.17, Look("234A59", "347789", "C7FFF9")),
              (79.17, Look("131B32", "2C3750", "8BB2E1")), (92.17, Look("2A3F6E", "3F5C96", "BFE6FF"))),
        accent=Look("5A1622", "4A1A2A", "FF6A4A"), enemy="000000", hot_enemy="FF3B2A", peak=92.17,
        hits=(103.17,)),      # the carrier's core goes on the last hit
    # Lobby gold, club magenta and violet, the service corridors' cold white-green, sodium orange in the garage.
    "genesis": Family(
        acts=((0.0, Look("796052", "8B6859", "FFDEAE")), (38.69, Look("5B3A66", "6B4A7C", "F0B4FF")),
              (104.33, Look("463E70", "544E86", "C9B8FF")), (137.15, Look("63386A", "76487E", "FFB0E8")),
              (186.41, Look("56696A", "6E8785", "D6FFF4")), (215.11, Look("6E5334", "80603A", "FFB869"))),
        accent=Look("B9C4CC", "D5DDE2", "FFFFFF"), enemy="000000", peak=186.41),
    # Ash grey and bone; the furnace on the peaks, blood red on the biggest hit.
    "emperor": Family(
        acts=((0.0, Look("646873", "77736E", "E7B87D")), (13.7, Look("72736E", "606D6B", "E2C397")),
              (189.2, Look("555E5A", "65766D", "BBC9B0")), (200.0, Look("5E636B", "636B78", "F5D2A2"))),
        # The red is bright enough for the near-black enemies of the peaks to stand off its fog.
        accent=Look("A01C20", "86191D", "FF5A40"), enemy="76505A", hot_enemy="241619",
        hot=Look("A85A2C", "8C4E2E", "FFB060"), peak=201.6,
        # The song is loud from end to end and its map hears no HIT: the band's own entries are named here.
        # After each dead stop (bars 26 and 71), the nave, half time, the last stand and the gallop.
        hits=(40.07, 89.67, 112.07, 137.67, 176.0, 231.23, 238.5)),      # 231.23: the gate Warhound is blown apart
}


def song_scene(track, duration):
    if track == "emperor":
        from .fortress import fortress, fortress_marks
        from .siege_choreography import add_emperor_rhythm, emperor_draft

        draft = emperor_draft(duration)
        stage, marks = fortress(draft), fortress_marks(draft)
    else:
        from .track_choreography import track_draft

        draft = track_draft(track, duration)
        if track == "derezzed":
            from .grid_chase import add_riders, grid_chase, grid_marks

            stage, marks = grid_chase(draft), grid_marks(draft)
        else:
            from .hotel import hotel, hotel_actions, hotel_marks

            stage, marks = hotel(draft), hotel_marks(draft)
    if stage.geometry is None:
        stage = replace(stage, geometry=street_geometry(draft, track, themed=True))
    draft = stage_targets(draft, marks)
    if track == "derezzed":
        draft, stage = add_riders(draft, stage)
        draft = add_grid_rhythm(draft)
    if track == "genesis":
        from .hotel_rhythm import add_hotel_rhythm

        draft = hotel_actions(draft)
        draft = add_hotel_rhythm(draft)
    if track == "emperor":
        for cue in draft["events"]:
            if cue.get("landmark") in ("Inner yard sentinel", "Scrap engine sentinel"):
                cue["enemy_type"] = "Minigun Turret"
        draft = add_emperor_rhythm(draft)
    preview, description = BRIEFINGS[track]
    cover_path = Path(__file__).with_name("covers") / (track + ".png")
    stage = replace(stage, preview_time=preview, description=description,
                    palette_cues=PALETTE_CUES[track],
                    cover=cover_path.read_bytes())
    return draft, add_perch_colliders(stage, draft)


# Levels written as modules of gunkata/levels/ add their BRIEFINGS, PALETTE_CUES and FAMILIES entries.
from .levels import install as _install_levels  # noqa: E402

_install_levels()
