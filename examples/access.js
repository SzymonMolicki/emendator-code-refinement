export function isGuest(user) {
  if (user === null) {
    return true;
  } else {
    return false;
  }
}

export function needsPassword(password) {
  return password === null ? true : false;
}

export function accessMode(isOwner, isLocked) {
  if (isOwner) {
    if (!isLocked) {
      return "edit";
    } else {
      return "view";
    }
  } else {
    return "view";
  }
}

export function loginDelay(attempts) {
  if (attempts < 3) {
    return 0;
  } else {
    return attempts * 10;
  }
}

export function attemptsLeft(limit, used) {
  return limit - used;
}
