from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import require_vip
from app.db.session import get_db
from app.models.entities import CommunityComment, CommunityLike, CommunityPost, Follow, User
from app.schemas.api import CommentCreate, CommentOut, MessageResponse, PostCreate, PostOut

router = APIRouter(prefix="/community", tags=["Comunidade"])


async def post_to_out(db: AsyncSession, post: CommunityPost, user_id: str) -> PostOut:
    likes_count = await db.scalar(select(func.count()).select_from(CommunityLike).where(CommunityLike.post_id == post.id)) or 0
    comments_count = await db.scalar(select(func.count()).select_from(CommunityComment).where(CommunityComment.post_id == post.id, CommunityComment.is_deleted.is_(False))) or 0
    liked = await db.scalar(select(CommunityLike).where(CommunityLike.post_id == post.id, CommunityLike.user_id == user_id))
    return PostOut.model_validate(post).model_copy(update={"likes_count": likes_count, "comments_count": comments_count, "liked_by_me": liked is not None})


@router.post("/posts", response_model=PostOut, status_code=status.HTTP_201_CREATED)
async def create_post(payload: PostCreate, current_user: User = Depends(require_vip), db: AsyncSession = Depends(get_db)):
    post = CommunityPost(user_id=current_user.id, text=payload.text, media_url=payload.media_url)
    db.add(post)
    await db.commit()
    await db.refresh(post)
    return await post_to_out(db, post, current_user.id)


@router.get("/feed", response_model=list[PostOut])
async def feed(current_user: User = Depends(require_vip), db: AsyncSession = Depends(get_db)):
    posts = list((await db.scalars(select(CommunityPost).where(CommunityPost.is_deleted.is_(False)).order_by(CommunityPost.created_at.desc()).limit(100))).all())
    return [await post_to_out(db, post, current_user.id) for post in posts]


@router.post("/posts/{post_id}/like", response_model=PostOut)
async def toggle_like(post_id: str, current_user: User = Depends(require_vip), db: AsyncSession = Depends(get_db)):
    post = await db.get(CommunityPost, post_id)
    if not post or post.is_deleted:
        raise HTTPException(status_code=404, detail="Publicação não encontrada")
    like = await db.scalar(select(CommunityLike).where(CommunityLike.post_id == post_id, CommunityLike.user_id == current_user.id))
    if like:
        await db.delete(like)
    else:
        db.add(CommunityLike(post_id=post_id, user_id=current_user.id))
    await db.commit()
    return await post_to_out(db, post, current_user.id)


@router.post("/posts/{post_id}/comments", response_model=CommentOut, status_code=status.HTTP_201_CREATED)
async def comment(post_id: str, payload: CommentCreate, current_user: User = Depends(require_vip), db: AsyncSession = Depends(get_db)):
    post = await db.get(CommunityPost, post_id)
    if not post or post.is_deleted:
        raise HTTPException(status_code=404, detail="Publicação não encontrada")
    item = CommunityComment(post_id=post_id, user_id=current_user.id, text=payload.text)
    db.add(item)
    await db.commit()
    await db.refresh(item)
    return item


@router.get("/posts/{post_id}/comments", response_model=list[CommentOut])
async def list_comments(post_id: str, current_user: User = Depends(require_vip), db: AsyncSession = Depends(get_db)):
    return list((await db.scalars(select(CommunityComment).where(CommunityComment.post_id == post_id, CommunityComment.is_deleted.is_(False)).order_by(CommunityComment.created_at))).all())


@router.post("/users/{user_id}/follow", response_model=MessageResponse)
async def toggle_follow(user_id: str, current_user: User = Depends(require_vip), db: AsyncSession = Depends(get_db)):
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Você não pode seguir a si mesma")
    target = await db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    follow = await db.scalar(select(Follow).where(Follow.follower_id == current_user.id, Follow.followed_id == user_id))
    if follow:
        await db.delete(follow)
        message = "Você deixou de seguir este perfil"
    else:
        db.add(Follow(follower_id=current_user.id, followed_id=user_id))
        message = "Perfil seguido"
    await db.commit()
    return MessageResponse(message=message)
