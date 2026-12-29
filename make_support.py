import sys

from sqlalchemy import select

from app.database import SessionLocal
from app.models import User

email = sys.argv[1].lower()
# Second word is the role. No word = support.
role = sys.argv[2] if len(sys.argv) > 2 else "support"

if role not in ("employee", "support", "admin"):
    sys.exit("Role must be employee, support or admin")

with SessionLocal() as db:
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        print("No such user")
    else:
        user.role = role
        db.commit()
        print(email, "is now", role)