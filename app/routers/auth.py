from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import User
from app.schemas import LoginRequest, TokenResponse, UserResponse
from app.security import create_access_token, verify_password

router = APIRouter(prefix="/api/v1/auth", tags=["Auth"])


@router.post("/login", response_model=TokenResponse, summary="Se connecter et obtenir un jeton")
def login(credentials: LoginRequest, db: Session = Depends(get_db)):
    """Retourne un jeton JWT à envoyer ensuite dans l'en-tête `Authorization: Bearer <jeton>`."""
    user = db.query(User).filter(User.email == credentials.email.lower()).first()
    if user is None or not verify_password(credentials.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Email ou mot de passe incorrect.")
    return TokenResponse(access_token=create_access_token(user.id), user_id=user.id)


@router.get("/me", response_model=UserResponse, summary="Profil de l'utilisateur connecté")
def me(current_user: User = Depends(get_current_user)):
    return current_user
