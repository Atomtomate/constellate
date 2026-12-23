import { useLayoutEffect } from "react";
import { Navigate, NavLink, Outlet, useLocation, useNavigationType } from "react-router-dom";

import { ErrorNotice } from "../components/ErrorNotice";
import { useSession } from "../hooks/useSession";
import { useSignOut } from "../hooks/useSignOut";

/**
 * The guard and the chrome of every signed-in screen. The guard is a courtesy that spares a
 * signed-out visitor a screen of failures; the API refuses them regardless.
 */
export function SignedInLayout() {
  const session = useSession();
  const signOut = useSignOut();
  const location = useLocation();
  const navigationType = useNavigationType();

  // A link opens its screen at the top. Back is the browser's to restore, and a filter stays on
  // its path, so the path alone decides when this runs.
  useLayoutEffect(() => {
    if (navigationType === "PUSH") window.scrollTo(0, 0);
  }, [location.pathname]);

  switch (session.status) {
    case "pending":
      return (
        <main className="narrow">
          <p>Checking session&hellip;</p>
        </main>
      );
    case "signed-out":
      return (
        <Navigate
          to="/sign-in"
          replace
          state={{ from: location.pathname + location.search + location.hash }}
        />
      );
    case "unavailable":
      return (
        <main className="narrow">
          <ErrorNotice error={session.error} onRetry={() => void session.refetch()} />
        </main>
      );
    case "signed-in":
      return (
        <>
          <header className="bar">
            <h1>Constellate</h1>
            <button type="button" onClick={() => signOut.mutate()} disabled={signOut.isPending}>
              Sign out
            </button>
          </header>
          <nav aria-label="Screens" className="nav">
            <NavLink to="/timeline">Timeline</NavLink>
            <NavLink to="/totals">Totals</NavLink>
            <NavLink to="/sources">Sources</NavLink>
          </nav>
          {signOut.isError && <ErrorNotice error={signOut.error} onRetry={() => signOut.mutate()} />}
          <main>
            <Outlet />
          </main>
        </>
      );
  }
}
