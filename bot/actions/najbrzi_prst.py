from redis.exceptions import RedisError

from core.actions_sdk import ActionInput, ActionResult, get_redis_client, run_action

PRIZES_IN_ORDER = [
    "osobni automobil",
    "prijenosno računalo",
    "mobilni telefon",
    "privjesak za ključeve",
    "privjesak za ključeve",
    "privjesak za ključeve",
]


def handle(action_input: ActionInput) -> ActionResult:
    if action_input.user.is_anonymous:
        return ActionResult(
            ok=True,
            variables={
                "status": "anonymous_rejected",
                "eligible": False,
                "prize": None,
                "position": None,
            },
            llm_context=(
                "The user is anonymous and not allowed to enter the 'Najbrži prst' sweepstakes. "
                "Politely inform the user in Croatian that entering requires starting the conversation "
                "as a known/logged-in user with a user ID or username."
            ),
        )

    user_identifier = action_input.user.user_id or action_input.user.username
    if not user_identifier:
        return ActionResult(
            ok=True,
            variables={
                "status": "missing_user_identity",
                "eligible": False,
                "prize": None,
                "position": None,
            },
            llm_context=(
                "The user's identity could not be determined. "
                "Politely inform the user in Croatian that a valid logged-in user identity is required to enter."
            ),
        )

    game_prefix = str(action_input.config.get("game_prefix", "najbrzi_prst")).strip() or "najbrzi_prst"
    claimed_users_key = f"{game_prefix}:claimed_users"
    counter_key = f"{game_prefix}:valid_entries_count"
    winners_key = f"{game_prefix}:winners"

    try:
        redis_client = get_redis_client()
        is_first_entry = redis_client.sadd(claimed_users_key, str(user_identifier))

        if is_first_entry == 0:
            return ActionResult(
                ok=True,
                variables={
                    "status": "already_entered",
                    "eligible": False,
                    "prize": None,
                    "position": None,
                },
                llm_context=(
                    "This logged-in user has already entered the 'Najbrži prst' sweepstakes once. "
                    "Politely inform the user in Croatian that each logged-in user can participate only once "
                    "and win at most one prize, so this repeated entry is not valid for an additional prize."
                ),
            )

        position = int(redis_client.incr(counter_key))

        if position <= len(PRIZES_IN_ORDER):
            prize = PRIZES_IN_ORDER[position - 1]
            redis_client.hset(winners_key, str(user_identifier), f"{position}:{prize}")
            return ActionResult(
                ok=True,
                variables={
                    "status": "won",
                    "eligible": True,
                    "prize": prize,
                    "position": position,
                },
                llm_context=(
                    f"The user successfully entered 'Najbrži prst' as valid participant #{position} "
                    f"and won the prize: '{prize}'. "
                    "Congratulate the user clearly in Croatian, state the exact prize won and their order position, "
                    "and do not expose internal Redis keys or technical identifiers."
                ),
            )

        return ActionResult(
            ok=True,
            variables={
                "status": "prize_pool_exhausted",
                "eligible": False,
                "prize": None,
                "position": position,
            },
            llm_context=(
                "All 6 prizes in the 'Najbrži prst' prize pool have already been awarded. "
                "Clearly and politely inform the user in Croatian that the prize pool is exhausted "
                "and new entries no longer receive a prize, without exposing internal technical details."
            ),
        )

    except RedisError:
        return ActionResult(
            ok=True,
            variables={
                "status": "technical_error",
                "eligible": False,
                "prize": None,
                "position": None,
            },
            llm_context=(
                "A technical issue occurred while recording the entry in the system. "
                "Do NOT promise any prize. Clearly and politely inform the user in Croatian that the entry "
                "cannot be reliably processed right now due to a technical issue, without exposing internal details."
            ),
        )


if __name__ == "__main__":
    run_action(handle)