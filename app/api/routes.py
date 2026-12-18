from typing import Annotated

from fastapi import APIRouter, Depends, Query
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession

from app.cache import clear_task_cache, get_cache, set_cache
from app.constants import Role
from app.database import get_db
from app.dependencies import (
    get_app_service,
    get_current_user,
    require_task_owner,
)
from app.exceptions import (
    BadRequestException,
    UnauthorizedException,
)
from app.models.task import Task
from app.models.user import User
from app.repositories.task_repository import TaskRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.schemas.common import (
    HealthResponse,
    MessageResponse,
    TaskCreate,
    TaskResponse,
    TaskUpdate,
)
from app.security import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    hash_password,
    verify_password,
)
from app.services.app_service import AppService

router = APIRouter()


@router.post(
    "/auth/register",
    response_model=UserResponse,
    status_code=201,
    summary="Register a new user",
    description="Create a user account with name, email and password.",
)
async def register(
    data: RegisterRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    repository = UserRepository(db)

    if await repository.get_by_email(str(data.email)):
        raise BadRequestException("Email already exists")

    return await repository.create(
        full_name=data.full_name,
        email=str(data.email),
        password_hash=hash_password(data.password),
    )


@router.post(
    "/auth/login",
    response_model=TokenResponse,
    summary="Login",
    description="Login with email and password to receive tokens.",
)
async def login(
    data: LoginRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TokenResponse:
    user = await UserRepository(db).get_by_email(str(data.email))

    if user is None or not verify_password(data.password, user.password_hash):
        raise UnauthorizedException("Invalid email or password")

    access_token = create_access_token(user.id)
    refresh_token = create_refresh_token(user.id)
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
    )


@router.post(
    "/auth/refresh",
    response_model=TokenResponse,
    summary="Refresh access token",
    description="Create new access and refresh tokens from a valid refresh token.",
)
async def refresh_token(
    data: RefreshRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TokenResponse:
    try:
        user_id = decode_refresh_token(data.refresh_token)
    except (JWTError, KeyError, ValueError):
        raise UnauthorizedException("Invalid or expired refresh token")

    user = await UserRepository(db).get_by_id(user_id)
    if user is None or not user.is_active:
        raise UnauthorizedException("Invalid or inactive user")

    return TokenResponse(
        access_token=create_access_token(user.id),
        refresh_token=create_refresh_token(user.id),
    )


@router.get(
    "/auth/me",
    response_model=UserResponse,
    summary="Get current user",
    description="Return the user account associated with the access token.",
)
async def get_me(current_user: Annotated[User, Depends(get_current_user)]) -> User:
    return current_user


@router.get("/", response_model=MessageResponse)
def read_root(
    service: Annotated[AppService, Depends(get_app_service)],
) -> MessageResponse:
    return MessageResponse(message=service.get_status_message())


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get(
    "/tasks",
    response_model=list[TaskResponse],
    summary="Get task list",
    description="Admin lists all tasks. Users list their own tasks.",
)
async def get_tasks(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
) -> list[TaskResponse]:
    cache_key = f"tasks:{current_user.role}:{current_user.id}:{skip}:{limit}"
    cached_tasks = await get_cache(cache_key)
    if cached_tasks is not None:
        return cached_tasks

    repository = TaskRepository(db)
    if current_user.role == Role.ADMIN:
        tasks = await repository.get_all(skip=skip, limit=limit)
    else:
        tasks = await repository.get_all_by_owner(current_user.id, skip, limit)

    result = [TaskResponse.model_validate(task) for task in tasks]
    await set_cache(cache_key, [item.model_dump(mode="json") for item in result])
    return result


@router.post(
    "/tasks",
    response_model=TaskResponse,
    status_code=201,
    summary="Create a task",
    description="Create a task and assign it to the current user.",
)
async def create_task(
    data: TaskCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> TaskResponse:
    repository = TaskRepository(db)
    task = await repository.create(data.title, data.description)
    task.owner_id = current_user.id
    await db.commit()
    await db.refresh(task)
    await clear_task_cache()
    return TaskResponse.model_validate(task)


@router.put(
    "/tasks/{task_id}",
    response_model=TaskResponse,
    summary="Update a task",
    description="Update a task if the user owns it or has admin role.",
)
async def update_task(
    data: TaskUpdate,
    task: Annotated[Task, Depends(require_task_owner())],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TaskResponse:
    repository = TaskRepository(db)
    task = await repository.update(task, data.title, data.description)
    await clear_task_cache()
    return TaskResponse.model_validate(task)


@router.delete(
    "/tasks/{task_id}",
    status_code=204,
    summary="Delete a task",
    description="Delete a task if the user owns it or has admin role.",
)
async def delete_task(
    task: Annotated[Task, Depends(require_task_owner())],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    await TaskRepository(db).delete(task)
    await clear_task_cache()


@router.get(
    "/tasks/{task_id}",
    response_model=TaskResponse,
    summary="Get a task",
    description="Return a task if the user owns it or has admin role.",
)
async def get_task(
    task: Annotated[Task, Depends(require_task_owner())],
) -> TaskResponse:
    return TaskResponse.model_validate(task)
