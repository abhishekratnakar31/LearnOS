from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.curriculum import TopicPrerequisite


async def validate_no_prerequisite_cycle(
    db: AsyncSession,
    topic_id: int,
    new_prerequisite_ids: list[int],
) -> None:
    """Ensure adding prerequisite edges does not create a cycle in the topic DAG."""
    if topic_id in new_prerequisite_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A topic cannot be a prerequisite of itself.",
        )

    result = await db.execute(select(TopicPrerequisite.topic_id, TopicPrerequisite.prerequisite_topic_id))
    adjacency: dict[int, list[int]] = {}
    for t_id, p_id in result.all():
        if t_id != topic_id:
            adjacency.setdefault(t_id, []).append(p_id)
    adjacency[topic_id] = list(new_prerequisite_ids)

    # DFS from each new prerequisite to see if we can reach topic_id
    visited: set[int] = set()

    def can_reach(current: int, target: int) -> bool:
        if current == target:
            return True
        if current in visited:
            return False
        visited.add(current)
        for prereq in adjacency.get(current, []):
            if can_reach(prereq, target):
                return True
        return False

    for prereq_id in new_prerequisite_ids:
        visited.clear()
        if can_reach(prereq_id, topic_id):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Circular prerequisite detected in topic graph.",
            )

