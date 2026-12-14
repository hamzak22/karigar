// Whether this account has seen the safety notice on this device (NFR-SAF-3). It stays after
// logout, so the notice shows once per person rather than once per session.

const key = (userId: number) => `karigar.safety-seen.${userId}`

export const safetySeen = (userId: number) => localStorage.getItem(key(userId)) !== null
export const markSafetySeen = (userId: number) => localStorage.setItem(key(userId), '1')
