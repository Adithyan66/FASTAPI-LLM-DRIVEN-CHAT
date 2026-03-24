import json
from pathlib import Path

from models.schemas import Session

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_FILE = DATA_DIR / "data.json"
SESSION_FILE = DATA_DIR / "session.json"


def load_data() -> dict:
    with open(DATA_FILE, "r") as f:
        return json.load(f)


def save_data(data: dict) -> None:
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=2)


def load_session() -> Session:
    with open(SESSION_FILE, "r") as f:
        return Session(**json.load(f))


def save_session(session: Session) -> None:
    with open(SESSION_FILE, "w") as f:
        json.dump(session.model_dump(), f, indent=2)


def reset_session() -> Session:
    session = Session()
    save_session(session)
    return session


def add_user_to_data(session: Session) -> None:
    data = load_data()
    for country in data["countries"]:
        if country["name"] == session.country:
            for state in country["states"]:
                if state["name"] == session.state:
                    for district in state["districts"]:
                        if district["name"] == session.district:
                            for ward in district["wards"]:
                                if ward["name"] == session.ward:
                                    ward["users"].append(session.name)
                                    save_data(data)
                                    return
