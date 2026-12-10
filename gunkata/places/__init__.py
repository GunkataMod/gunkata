"""Places-first geometry, named anchors and paper checks."""
from .anchors import Anchor, from_design, load_anchors, save_anchors
from .geo import Geo, merge_boxes, sub_box
from .kinds import build_places, hall, open_field, piers, street, tight, void
from .check import check_places, summary


def places_only():
    """Whether a level builder should omit its chart-driven dressing."""
    import os
    return os.environ.get('GUNKATA_PLACES_ONLY') == '1'
