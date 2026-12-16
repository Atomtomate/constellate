import { Navigate, Route, Routes } from "react-router-dom";

import { NotFound } from "./routes/NotFound";
import { SignIn } from "./routes/SignIn";
import { SignedInLayout } from "./routes/SignedInLayout";
import { Sources } from "./routes/Sources";
import { Timeline } from "./routes/Timeline";
import { Totals } from "./routes/Totals";

/**
 * The routed shell. The API answers only under `/api`, so this app owns every other path.
 * Everything but `/sign-in` sits inside the layout's guard, `NotFound` included: a
 * signed-out visitor reaches nothing else, not even a 404 that confirms a path is unused.
 */
export function App() {
  return (
    <Routes>
      <Route path="/sign-in" element={<SignIn />} />
      <Route element={<SignedInLayout />}>
        <Route index element={<Navigate to="/timeline" replace />} />
        <Route path="/timeline" element={<Timeline />} />
        <Route path="/totals" element={<Totals />} />
        <Route path="/sources" element={<Sources />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
