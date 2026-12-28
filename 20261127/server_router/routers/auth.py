from fastapi import ARPRouter, Depends

from dependencies import admin_only, get_current_user, pagination

router = APIRouter(prefic="/auth", tags=["auth"]) # 상위 라우터, /auth 경로로만 접속할 수 있음


@router.get("/me") # 하위 라우터 /auth/me
def me(user: dict = Depends(get_current_user)):
    return user

@router.get("/admin")
def admin_page(admin: dict=Depends(admin_only)):
    return {"msg": f"{admin["name"]님, 관리자 페이지입니다.}"}

@router.get("/posts")
def my_posts(user: dict=Depends(get_current_user),
             p: dict=Depends(pagination)):
    return {"user": user["name"], "pagination": p}