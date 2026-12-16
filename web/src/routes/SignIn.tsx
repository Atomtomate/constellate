import { useRef, useState, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import { isUnauthenticated } from "../api/errors";
import { ErrorNotice } from "../components/ErrorNotice";
import { useSignIn } from "../hooks/useSignIn";

/**
 * The sign-in form, outside the guard. Success goes back to where the guard turned the
 * visitor away (`state.from`), else to the index.
 */
export function SignIn() {
  const [password, setPassword] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const signIn = useSignIn();
  const navigate = useNavigate();
  const { state } = useLocation();
  const from = typeof state?.from === "string" ? state.from : "/";

  function submit(event: FormEvent) {
    event.preventDefault();
    signIn.mutate(password, {
      onSuccess: () => navigate(from, { replace: true }),
      onError: () => input.current?.select(),
    });
  }

  return (
    <main className="narrow">
      <h1>Constellate</h1>
      <form onSubmit={submit}>
        <label htmlFor="password">Password</label>
        <input
          id="password"
          ref={input}
          type="password"
          autoComplete="current-password"
          autoFocus
          required
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
        <button type="submit" disabled={signIn.isPending}>
          Sign in
        </button>
      </form>
      {signIn.isError &&
        (isUnauthenticated(signIn.error) ? (
          <p role="alert" className="notice">
            That password was not accepted
          </p>
        ) : (
          <ErrorNotice error={signIn.error} />
        ))}
    </main>
  );
}
