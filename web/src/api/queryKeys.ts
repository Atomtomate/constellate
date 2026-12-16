/**
 * Query keys shared across modules. A key lives here as soon as a second module needs
 * it -- at that point a rename at one end silently breaks the other, and centralising the
 * constant makes the mismatch a compile error rather than a missed refresh.
 */

/** Shared query keys, one property per endpoint family. */
export const queryKeys = {
  /** `GET /me` -- who is signed in; every sign-in, sign-out and expiry ends as this changing. */
  session: ["session"] as const,
} as const;
