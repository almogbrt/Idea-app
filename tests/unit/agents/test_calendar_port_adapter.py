from app.agents.google_calendar.calendar_port_adapter import _to_entity


def test_event_colour_is_passed_through() -> None:
    event = _to_entity(
        {
            "id": "e1",
            "summary": "IDEA",
            "start": {"dateTime": "2026-12-17T10:00:00+02:00"},
            "end": {"dateTime": "2026-12-17T11:00:00+02:00"},
            "colorId": "3",
        }
    )
    assert event.color_id == "3"


def test_event_without_colour_uses_calendar_default() -> None:
    event = _to_entity({"id": "e2", "start": {"date": "2026-12-17"}, "end": {"date": "2026-12-18"}})
    assert event.color_id is None
