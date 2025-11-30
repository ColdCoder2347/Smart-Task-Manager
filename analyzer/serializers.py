from rest_framework import serializers

class TaskSerializer(serializers.Serializer):
    id = serializers.IntegerField(required=True)
    title = serializers.CharField()
    due_date = serializers.DateField(required=False, allow_null=True)
    estimated_hours = serializers.FloatField()
    importance = serializers.IntegerField()

    # A list of dependency IDs (NOT M2M)
    dependencies = serializers.ListField(
        child=serializers.IntegerField(),
        required=False
    )

    def to_representation(self, instance):
        rep = {
            "id": instance.id,
            "title": instance.title,
            "due_date": instance.due_date,
            "estimated_hours": instance.estimated_hours,
            "importance": instance.importance,
        }

        # For in-memory objects (Analyze + Suggest POST)
        if hasattr(instance, "dependencies_list"):
            rep["dependencies"] = [t.id for t in instance.dependencies_list]

        # For DB objects (Suggest GET)
        elif hasattr(instance, "dependencies"):
            rep["dependencies"] = [t.id for t in instance.dependencies.all()]

        return rep
