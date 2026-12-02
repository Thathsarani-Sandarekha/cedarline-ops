"""Bootstrap a local demo database without Docker, then load example records."""
from app.upgrade_local import upgrade
from app.seed import main as seed

if __name__ == '__main__':
    upgrade()
    seed()
    print('Local demo database initialized. Start: python -m uvicorn app.main:app --reload')
