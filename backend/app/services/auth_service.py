from datetime import timedelta
from jose import jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session
from sqlalchemy import or_
from app.config import settings
from app.models.user import User
from app.utils.time import utc_now

pwd_context = CryptContext(
    # Use pbkdf2_sha256 for stable cross-platform hashing.
    # Keep bcrypt in the list so previously stored bcrypt hashes still verify.
    schemes=["pbkdf2_sha256", "bcrypt"],
    deprecated="auto"
)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: timedelta = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = utc_now() + expires_delta
    else:
        expire = utc_now() + timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(
        to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM
    )
    return encoded_jwt


def authenticate_user(db: Session, username: str, password: str):
    user = db.query(User).filter(
        or_(User.username == username, User.email == username)
    ).first()
    if not user:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user


def create_user(
    db: Session, username: str, email: str,
    password: str, full_name: str = None,
    grade_class: str = None, favorite_subject: str = None
) -> User:
    hashed = get_password_hash(password)
    user = User(
        username=username,
        email=email,
        hashed_password=hashed,
        full_name=full_name,
        grade_class=grade_class,
        favorite_subject=favorite_subject
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user
