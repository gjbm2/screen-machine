import pytest
import json
from datetime import datetime, timedelta
from collections import deque
from flask import Flask
from routes.scheduler_api import scheduler_bp
from routes.scheduler_utils import EventEntry, active_events, event_history

# Events have one scope since 0a7550a53: a destination's id, a group's name or "global" (the old scope "dest" /
# "group" + destination / group fields, all_destinations and determine_scope_type went then).

@pytest.fixture
def test_client():
    app = Flask(__name__)
    app.config['TESTING'] = True
    app.register_blueprint(scheduler_bp, url_prefix="/api")   # as app.py mounts it (API_PREFIX)
    return app.test_client()

@pytest.fixture
def clean_events_state(clean_scheduler_state, test_destinations):
    """Reset event-related state before and after tests."""
    # Clear before test
    active_events.clear()
    event_history.clear()
    
    yield
    
    # Clear after test
    active_events.clear()
    event_history.clear()

def test_throw_and_get_event(test_client, clean_events_state):
    """Test throwing an event and retrieving it."""
    dest_id = "test_dest"
    
    # Throw an event using the unified endpoint
    response = test_client.post(
        "/api/schedulers/events/throw",
        json={
            "event": "test_event",
            "display_name": "Test Event",
            "scope": dest_id,
            "ttl": "300s",
            "payload": {"test": "data"}
        }
    )
    
    # Check response
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data["status"] == "queued"
    assert data["key"] == "test_event"
    assert dest_id in data["destinations"]
    
    # Get events
    response = test_client.get(f"/api/schedulers/events?destination={dest_id}")
    
    # Check events response
    assert response.status_code == 200
    data = json.loads(response.data)
    assert "queue" in data
    assert "history" in data
    
    # Check queue
    assert len(data["queue"]) == 1
    event = data["queue"][0]
    assert event["key"] == "test_event"
    assert event["display_name"] == "Test Event"
    assert event["has_payload"] is True
    
    # Check history: an event still queued is listed there only (get_events_for_destination, since b8cde9b3c)
    assert len(data["history"]) == 0
    
    # Also test the unified endpoint with scope parameter
    response = test_client.post(
        "/api/schedulers/events/throw",
        json={
            "event": "direct_event",
            "scope": dest_id,
            "ttl": "300s"
        }
    )
    
    # Check response
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data["status"] == "queued"
    assert data["key"] == "direct_event"
    assert dest_id in data["destinations"]

def test_throw_and_clear_event(test_client, clean_events_state):
    """Test throwing an event and clearing it."""
    dest_id = "test_dest"
    
    # Throw an event using the unified endpoint
    test_client.post(
        "/api/schedulers/events/throw",
        json={
            "event": "test_event",
            "scope": dest_id,
            "ttl": "300s"
        }
    )
    
    # Verify it was stored
    response = test_client.get(f"/api/schedulers/events?destination={dest_id}")
    data = json.loads(response.data)
    assert len(data["queue"]) == 1
    
    # Clear the event
    response = test_client.delete(f"/api/schedulers/events?destination={dest_id}")
    
    # Check clear response
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data["cleared_active"] == 1
    
    # Verify it was cleared
    response = test_client.get(f"/api/schedulers/events?destination={dest_id}")
    data = json.loads(response.data)
    assert len(data["queue"]) == 0

def test_global_event_api(test_client, clean_events_state, monkeypatch):
    """Test throwing a global event."""
    # "global" is every destination with a bucket
    monkeypatch.setattr("routes.scheduler_utils.get_destinations_for_group",
                        lambda scope: ["dest1", "dest2", "dest3"] if scope == "global" else [])
    
    # Throw a global event
    response = test_client.post(
        "/api/schedulers/events/throw",
        json={
            "event": "global_event",
            "scope": "global",
            "ttl": "60s"
        }
    )
    
    # Check response
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data["status"] == "queued"
    assert len(data["destinations"]) == 3
    assert "dest1" in data["destinations"]
    assert "dest2" in data["destinations"]
    assert "dest3" in data["destinations"]
    
    # Verify events were created for each destination
    assert "dest1" in active_events
    assert "global_event" in active_events["dest1"]
    assert "dest2" in active_events
    assert "global_event" in active_events["dest2"]
    assert "dest3" in active_events
    assert "global_event" in active_events["dest3"]

def test_group_event_api(test_client, clean_events_state, monkeypatch):
    """Test throwing a group event."""
    # Mock group_destinations
    def mock_get_destinations(group_id):
        if group_id == "test_group":
            return ["dest1", "dest2"]
        return []
    
    monkeypatch.setattr("routes.scheduler_utils.get_destinations_for_group", mock_get_destinations)
    
    # Throw a group event 
    response = test_client.post(
        "/api/schedulers/events/throw",
        json={
            "event": "group_event",
            "scope": "test_group",
            "ttl": "60s"
        }
    )
    
    # Check response
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data["status"] == "queued"
    assert data["destinations"] == ["dest1", "dest2"]
    
    # Verify events were created for each destination in the group
    assert "dest1" in active_events
    assert "group_event" in active_events["dest1"]
    assert "dest2" in active_events
    assert "group_event" in active_events["dest2"] 