from fastapi import Header


async def current_user_id(x_user_id: str | None = Header(default=None)) -> str:
    return x_user_id or "demo-user"

