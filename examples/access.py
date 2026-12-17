def is_guest(user):
    if user is None:
        return True
    else:
        return False


def needs_password(password):
    return True if password is None else False


def access_mode(is_owner, is_locked):
    if is_owner:
        if not is_locked:
            return "edit"
        else:
            return "view"
    else:
        return "view"


def login_delay(attempts):
    if attempts < 3:
        return 0
    else:
        return attempts * 10


def attempts_left(limit, used):
    return limit - used
