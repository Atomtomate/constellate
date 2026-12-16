import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";

import { App } from "./App";
import "./index.css";

/**
 * The application root: QueryClient, BrowserRouter, App. No retries: the default's three
 * backed-off ones hold a 401 on a spinner for seven seconds, and the UI has Retry. A
 * 30 s `staleTime` keeps a window focus from re-requesting every page of a list.
 */
const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: false, staleTime: 30_000 } },
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
