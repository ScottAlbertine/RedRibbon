from enum import Enum


class OldEventType(Enum):
    IMPRESSION = "impression"
    CLICK = "click"
    CONVERSION = "conversion"


class EventType(Enum):
    VIEW = "view"
    TAP = "tap"
    BUY = "buy"
