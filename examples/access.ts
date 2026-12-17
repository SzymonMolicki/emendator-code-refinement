export function isGuest(user: string | null): boolean {
  if (user === null) {
    return true;
  } else {
    return false;
  }
}

export function needsPassword(password: string | null): boolean {
  return password === null ? true : false;
}

export function accessMode(isOwner: boolean, isLocked: boolean): string {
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

export function loginDelay(attempts: number): number {
  if (attempts < 3) {
    return 0;
  } else {
    return attempts * 10;
  }
}

export function attemptsLeft(limit: number, used: number): number {
  return limit - used;
}
