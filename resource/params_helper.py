import logging

logger = logging.getLogger(__name__)


def do(payload, config, plugin_config, inputs):
    """Populate dynamic SELECT choices for macro parameters."""
    param_name = payload.get("parameterName")

    if param_name == "new_owner":
        return _list_active_users()

    return {"choices": []}


def _list_active_users():
    import dataiku

    client = dataiku.api_client()
    try:
        users = client.list_users()
    except Exception as e:
        logger.warning("Could not list users: %s", e)
        return {"choices": []}

    active = [u for u in users if u.get("enabled", True)]
    active.sort(key=lambda u: (u.get("displayName") or u.get("login", "")).lower())

    return {
        "choices": [
            {
                "value": u["login"],
                "label": f"{u.get('displayName') or u['login']} ({u['login']})",
            }
            for u in active
        ]
    }
