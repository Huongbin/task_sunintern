from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.task import Task


class TaskRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_all(self, skip: int = 0, limit: int = 20) -> list[Task]:
        result = await self.session.execute(
            select(Task).order_by(Task.id).offset(skip).limit(limit)
        )
        return list(result.scalars().all())

    async def get_all_by_owner(
        self, owner_id: int, skip: int = 0, limit: int = 20
    ) -> list[Task]:
        result = await self.session.execute(
            select(Task)
            .where(Task.owner_id == owner_id)
            .order_by(Task.id)
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_by_id(self, task_id: int) -> Task | None:
        result = await self.session.execute(select(Task).where(Task.id == task_id))
        return result.scalar_one_or_none()

    async def create(
        self,
        title: str,
        description: str | None,
        owner_id: int,
    ) -> Task:
        task = Task(title=title, description=description, owner_id=owner_id)
        self.session.add(task)
        await self.session.commit()
        await self.session.refresh(task)
        return task

    async def update(
        self,
        task: Task,
        title: str | None,
        description: str | None,
        completed: bool | None,
    ) -> Task:
        if title is not None:
            task.title = title
        if description is not None:
            task.description = description
        if completed is not None:
            task.completed = completed
        await self.session.commit()
        await self.session.refresh(task)
        return task

    async def delete(self, task: Task) -> None:
        await self.session.delete(task)
        await self.session.commit()
