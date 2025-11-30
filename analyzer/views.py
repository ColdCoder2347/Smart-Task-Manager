from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from .models import Task
from .serializers import TaskSerializer
from .services.scoring import TaskScoringService
from .services.dependency import detect_cycles


# =====================================================================
#  POST /api/tasks/analyze/
# =====================================================================
class AnalyzeTasksView(APIView):

    def post(self, request):
        serializer = TaskSerializer(data=request.data, many=True)
        serializer.is_valid(raise_exception=True)

        validated = serializer.validated_data
        tasks = []
        task_map = {}

        # ---------------------------------------------------------------
        # Build virtual task objects
        # ---------------------------------------------------------------
        for item in validated:
            t = Task(
                id=item.get("id"),
                title=item.get("title"),
                due_date=item.get("due_date"),
                estimated_hours=item.get("estimated_hours"),
                importance=item.get("importance"),
            )

            # temporarily store dependency IDs
            t._dependency_ids = item.get("dependencies", [])
            tasks.append(t)
            task_map[t.id] = t

        # ---------------------------------------------------------------
        # Convert dependency IDs → actual objects
        # ---------------------------------------------------------------
        for t in tasks:
            t.dependencies_list = [
                task_map[d] for d in t._dependency_ids if d in task_map
            ]

        # ---------------------------------------------------------------
        # Cycle detection
        # ---------------------------------------------------------------
        has_cycle, cycle_nodes = detect_cycles(tasks)
        if has_cycle:
            return Response({
                "error": "Circular dependency detected",
                "cycle_nodes": cycle_nodes
            }, status=status.HTTP_400_BAD_REQUEST)

        # ---------------------------------------------------------------
        # Build dependency depth map
        # ---------------------------------------------------------------
        depth_map = {t.id: 0 for t in tasks}
        for t in tasks:
            for dep in t.dependencies_list:
                depth_map[dep.id] += 1

        scorer = TaskScoringService()
        results = []

        # ---------------------------------------------------------------
        # Compute final scores & explanations
        # ---------------------------------------------------------------
        for t in tasks:
            scoring = scorer.compute_full_scoring(t, depth_map)

            # Include task data with dependencies as IDs
            task_data = TaskSerializer(t).data
            task_data["dependencies"] = [d.id for d in t.dependencies_list]

            results.append({
                "task": task_data,
                "scores": scoring["scores"],
                "eisenhower": scoring["eisenhower_quadrant"],
                "deadline_adjusted": scoring["deadline_adjusted"],
                "explanation": scoring["explanation"]
            })

        # sort by final score
        results.sort(key=lambda x: x["scores"]["final_score"], reverse=True)

        return Response(results, status=status.HTTP_200_OK)


# =====================================================================
#  GET & POST  /api/tasks/suggest/
# =====================================================================
class SuggestTasksView(APIView):

    # -----------------------------------------------------------------
    # GET — Suggest from DATABASE
    # -----------------------------------------------------------------
    def get(self, request):
        tasks = list(Task.objects.all())

        if not tasks:
            return Response({
                "message": "No tasks found in database.",
                "hint": "Use Django admin or POST /api/tasks/analyze/ to add tasks."
            }, status=status.HTTP_200_OK)

        # Build dependency objects
        for t in tasks:
            t.dependencies_list = list(t.dependencies.all())

        depth_map = {t.id: 0 for t in tasks}
        for t in tasks:
            for dep in t.dependencies_list:
                depth_map[dep.id] += 1

        scorer = TaskScoringService()
        scored_list = []

        for t in tasks:
            scoring = scorer.compute_full_scoring(t, depth_map)
            scored_list.append((scoring["scores"]["final_score"], t, scoring))

        scored_list.sort(reverse=True, key=lambda x: x[0])
        top3 = scored_list[:3]

        results = []
        for final_score, task_obj, scoring in top3:
            task_data = TaskSerializer(task_obj).data
            task_data["dependencies"] = [d.id for d in task_obj.dependencies_list]

            results.append({
                "task": task_data,
                "scores": scoring["scores"],
                "eisenhower": scoring["eisenhower_quadrant"],
                "explanation": scoring["explanation"]
            })

        return Response(results, status=status.HTTP_200_OK)

    # -----------------------------------------------------------------
    # POST — Suggest from JSON input
    # -----------------------------------------------------------------
    def post(self, request):
        serializer = TaskSerializer(data=request.data, many=True)
        serializer.is_valid(raise_exception=True)

        validated = serializer.validated_data
        tasks = []
        task_map = {}

        for item in validated:
            t = Task(
                id=item.get("id"),
                title=item.get("title"),
                due_date=item.get("due_date"),
                estimated_hours=item.get("estimated_hours"),
                importance=item.get("importance")
            )
            t._dependency_ids = item.get("dependencies", [])
            tasks.append(t)
            task_map[t.id] = t

        for t in tasks:
            t.dependencies_list = [
                task_map[d] for d in t._dependency_ids if d in task_map
            ]

        depth_map = {t.id: 0 for t in tasks}
        for t in tasks:
            for dep in t.dependencies_list:
                depth_map[dep.id] += 1

        scorer = TaskScoringService()
        scored_list = []

        for t in tasks:
            scoring = scorer.compute_full_scoring(t, depth_map)
            scored_list.append((scoring["scores"]["final_score"], t, scoring))

        scored_list.sort(reverse=True, key=lambda x: x[0])
        top3 = scored_list[:3]

        results = []
        for final_score, t, scoring in top3:
            task_data = TaskSerializer(t).data
            task_data["dependencies"] = [d.id for d in t.dependencies_list]

            results.append({
                "task": task_data,
                "scores": scoring["scores"],
                "eisenhower": scoring["eisenhower_quadrant"],
                "deadline_adjusted": scoring["deadline_adjusted"],
                "explanation": scoring["explanation"]
            })

        return Response(results, status=status.HTTP_200_OK)
