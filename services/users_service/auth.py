import bcrypt

def get_password_hash(password: str)->str:
    if isinstance(password, (int,float)):
        password = str(password)
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')

def verify_password(plain_password: str, hashed_password: str)->bool:
    if isinstance(plain_password, (int, float)):
        plain_password = str(plain_password)
    try:
        return bcrypt.checkpw(
            plain_password.encode('utf-8'),
            hashed_password.encode('uft-8')
        )
    except Exception:
        return False
