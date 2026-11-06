from fastapi import APIRouter

from app.api.deps import DB, CurrentUser, Now
from app.schemas.simulator import SimulateIn, SimulationOut
from app.services import simulator

router = APIRouter(tags=["simulator"])


@router.post("/simulate/purchase", response_model=SimulationOut)
def simulate_purchase(body: SimulateIn, user: CurrentUser, db: DB, now: Now):
    """ "Can I afford it?" Before/after numbers for a one-off purchase this cycle. Nothing is
    saved. Reproducible: the same request on the same day gives the same answer."""
    return simulator.simulate(db, user, body, now)
