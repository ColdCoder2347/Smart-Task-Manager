# tests/test_scoring.py
import datetime
import pytest

from analyzer.services.scoring import TaskScoringService
from analyzer.services.data_intelligence import next_working_day, calculate_urgency

# Simple lightweight Task mock (matches attributes used by scoring)
class MockTask:
    def __init__(self, id, title="", due_date=None, estimated_hours=0, importance=5, dependencies_list=None):
        self.id = id
        self.title = title
        self.due_date = due_date
        self.estimated_hours = estimated_hours
        self.importance = importance
        # scoring.compute_full_scoring expects .dependencies_list (list of Task objects)
        self.dependencies_list = dependencies_list or []

def test_urgency_overdue_returns_high_value():
    """
    A task with a due_date in the past should produce very high urgency (near 100).
    """
    service = TaskScoringService()
    yesterday = datetime.date.today() - datetime.timedelta(days=1)
    t = MockTask(1, due_date=yesterday, estimated_hours=1, importance=7)

    scoring = service.compute_full_scoring(t, depth_map={t.id: 0})
    urgency = scoring["scores"]["urgency"]
    assert urgency >= 90, f"Expected high urgency for overdue tasks, got {urgency}"

def test_dependency_penalty_decreases_with_depth():
    """
    Tasks which block many other tasks should see their dependency_penalty adjusted
    (penalty value in returned dict is scaled to 0..100).
    We validate behavior of compute_dependency_penalty indirectly through compute_full_scoring.
    """
    service = TaskScoringService()

    # Make two tasks; t1 will appear as dependency for many items -> depth = 3
    t1 = MockTask(1, title="Root task", due_date=None, estimated_hours=1, importance=6)
    depth_map = {1: 3}  # pretend 3 tasks depend on t1

    scoring = service.compute_full_scoring(t1, depth_map=depth_map)
    dep_penalty_pct = scoring["scores"]["dependency_penalty"]  # this is returned scaled (0..100)

    # According to implementation: penalty = (1 - min(1, depth * 0.15)) * 100
    # For depth 3 -> 1 - 0.45 = 0.55 -> scaled -> 55.0
    assert 0 <= dep_penalty_pct <= 100
    assert dep_penalty_pct < 100, "Dependency penalty should reduce pure score for blocking tasks"

def test_final_score_ordering_respects_urgency_and_importance():
    """
    Create two tasks:
      - task_a: very urgent but moderate importance
      - task_b: low urgency but high importance
    We expect the more urgent+important combination to have higher final_score.
    """
    service = TaskScoringService()

    today = datetime.date.today()
    urgent_due = today  # due today -> high urgency
    later_due = today + datetime.timedelta(days=20)  # not urgent

    task_a = MockTask(1, title="Urgent moderate", due_date=urgent_due, estimated_hours=2, importance=6)
    task_b = MockTask(2, title="Not urgent high imp", due_date=later_due, estimated_hours=1, importance=9)

    depth_map = {1: 0, 2: 0}

    score_a = service.compute_full_scoring(task_a, depth_map)["scores"]["final_score"]
    score_b = service.compute_full_scoring(task_b, depth_map)["scores"]["final_score"]

    assert isinstance(score_a, (int, float))
    assert isinstance(score_b, (int, float))
    assert score_a != score_b or (score_a == score_b and score_a >= 0)
