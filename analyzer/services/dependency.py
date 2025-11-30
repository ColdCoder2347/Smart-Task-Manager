def detect_cycles(tasks):
    """
    Detects circular dependencies between tasks.

    Args:
        tasks (list): List of Task objects with 'id' and 'dependencies_list'

    Returns:
        (has_cycle: bool, cycle_path: list)
    """

    # adjacency list: {task_id: [dependency_ids]}
    graph = {t.id: [d.id for d in t.dependencies_list] for t in tasks}

    visited = set()
    recursion_stack = set()
    parent = {}  # track traversal to reconstruct cycles

    cycle_path = []

    def dfs(node):
        nonlocal cycle_path

        visited.add(node)
        recursion_stack.add(node)

        for neighbor in graph.get(node, []):
            if neighbor not in visited:
                parent[neighbor] = node
                if dfs(neighbor):
                    return True

            elif neighbor in recursion_stack:
                # Cycle detected → reconstruct path
                cycle_path = reconstruct_cycle(parent, neighbor, node)
                return True

        recursion_stack.remove(node)
        return False

    # Run DFS from every node
    for t in tasks:
        if t.id not in visited:
            if dfs(t.id):
                return True, cycle_path

    return False, []


def reconstruct_cycle(parent, start, end):
    """
    Reconstructs the cycle path using the parent map.
    start → where the cycle begins
    end   → node that pointed back to start
    """
    path = [start]
    cur = end

    while cur != start:
        path.append(cur)
        cur = parent[cur]

    path.append(start)
    path.reverse()
    return path
