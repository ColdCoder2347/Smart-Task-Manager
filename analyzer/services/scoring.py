import datetime
from .data_intelligence import (
    calculate_urgency,
    next_working_day,
)

class TaskScoringService:

    # Default scoring weights (can be tweaked)
    W_IMPORTANCE = 0.40
    W_URGENCY = 0.30
    W_COMPLEXITY = 0.15
    W_DEPENDENCY = 0.15

    # ---------------------------------------------------------
    #  Main: Compute everything for task
    # ---------------------------------------------------------
    def compute_full_scoring(self, task, depth_map):

        # ----------------------------
        # 1. Subscores
        # ----------------------------
        importance_score = self.compute_importance(task.importance)
        urgency_score = calculate_urgency(task.due_date)
        complexity_score = self.compute_complexity(task.estimated_hours)
        dependency_penalty = self.compute_dependency_penalty(task, depth_map)

        # ----------------------------
        # 2. Weighted Final Score (0–100)
        # ----------------------------
        final_score = (
            importance_score * self.W_IMPORTANCE +
            urgency_score * self.W_URGENCY +
            complexity_score * self.W_COMPLEXITY +
            dependency_penalty * self.W_DEPENDENCY
        )

        final_score = round(final_score, 2)

        # ----------------------------
        # 3. Eisenhower Quadrant
        # ----------------------------
        eisenhower = self.eisenhower_quadrant(importance_score, urgency_score)

        # ----------------------------
        # 4. Human Explanation
        # ----------------------------
        explanation = self.build_explanation(
            task,
            importance_score,
            urgency_score,
            complexity_score,
            dependency_penalty
        )

        # ----------------------------
        # 5. Adjusted Deadline
        # ----------------------------
        deadline_adjusted = next_working_day(task.due_date) if task.due_date else None

        return {
            "scores": {
                "importance": round(importance_score * 100, 2),
                "urgency": round(urgency_score, 2),
                "complexity": round(complexity_score * 100, 2),
                "dependency_penalty": round(dependency_penalty * 100, 2),
                "final_score": final_score
            },
            "eisenhower_quadrant": eisenhower,
            "deadline_adjusted": str(deadline_adjusted) if deadline_adjusted else None,
            "explanation": explanation
        }

    # ---------------------------------------------------------
    #  Importance (0–1)
    # ---------------------------------------------------------
    def compute_importance(self, importance):
        return min(1, max(0, importance / 10))

    # ---------------------------------------------------------
    #  Complexity (inverse of hours)
    # ---------------------------------------------------------
    def compute_complexity(self, hours):
        """
        Low hours => easier => higher score.
        More hours => lower score.
        """
        if hours <= 0:
            return 1

        val = 1 / (hours + 1)
        return round(val, 3)

    # ---------------------------------------------------------
    #  Dependency Penalty (0–1)
    # ---------------------------------------------------------
    def compute_dependency_penalty(self, task, depth_map):
        """
        More dependencies = lower score.
        depth_map stores how many tasks depend on this task.
        """
        depth = depth_map.get(task.id, 0)

        # Convert dependency count to penalty
        penalty = 1 - min(1, depth * 0.15)

        return round(penalty, 3)

    # ---------------------------------------------------------
    #  Eisenhower Matrix
    # ---------------------------------------------------------
    def eisenhower_quadrant(self, importance_score, urgency_score):
        urgent = urgency_score >= 50
        important = importance_score >= 0.5

        if urgent and important:
            return "Q1 - Do First"
        if important and not urgent:
            return "Q2 - Schedule"
        if urgent and not important:
            return "Q3 - Delegate"
        return "Q4 - Eliminate"

    # ---------------------------------------------------------
    #  Explanation Builder
    # ---------------------------------------------------------
    def build_explanation(self, task, imp, urg, comp, dep):

        parts = []

        # Importance
        if imp >= 0.7:
            parts.append("High importance")
        elif imp >= 0.4:
            parts.append("Moderate importance")
        else:
            parts.append("Low importance")

        # Urgency
        if urg >= 80:
            parts.append("Extremely urgent")
        elif urg >= 50:
            parts.append("Highly urgent")
        elif urg >= 30:
            parts.append("Moderately urgent")
        else:
            parts.append("Low urgency")

        # Complexity
        if comp >= 0.5:
            parts.append("Simple task")
        elif comp >= 0.25:
            parts.append("Medium complexity")
        else:
            parts.append("Time-intensive task")

        # Dependencies
        dep_count = dep
        if dep_count <= 0.4:
            parts.append("Few or no dependencies")
        elif dep_count < 0.8:
            parts.append("Some dependencies")
        else:
            parts.append("Blocks many tasks")

        return ", ".join(parts)
