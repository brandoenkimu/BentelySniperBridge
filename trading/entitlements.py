from accounts.permissions import ROLE_RANK, user_rank

from .modelinfo import MODEL_INFO


def allowed_models(user):
    rank = user_rank(user)
    return [name for name, info in MODEL_INFO.items() if rank >= ROLE_RANK[info["min_role"]]]


def resolve_model(user, wanted):
    """The model a user may use for a symbol: the one the administrator chose if their plan allows it."""
    return wanted if wanted in allowed_models(user) else "logistic"
